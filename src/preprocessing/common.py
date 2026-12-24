"""Strict CSV I/O, shared representations, provenance and duplicate diagnostics."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[2]
VIETNAM = timezone(timedelta(hours=7))


def text(value):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(value or ""))).strip()


def fold(value):
    return "".join(c for c in unicodedata.normalize("NFD", text(value).casefold())
                   if unicodedata.category(c) != "Mn").replace("đ", "d")


def decimal(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        result = Decimal(str(value))
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def encoded(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path, required=()):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        columns = next(reader, [])
        if not columns or len(columns) != len(set(columns)) or not set(required) <= set(columns):
            raise ValueError(f"Invalid CSV headers: {path}")
        rows = []
        for number, row in enumerate(reader, 2):
            if len(row) != len(columns):
                raise ValueError(f"Malformed CSV at {path}:{number}")
            rows.append(dict(zip(columns, row)))
    return columns, rows


def write_csv(path, rows, columns):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="raise", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: encoded(v) for k, v in row.items()})
    temporary.replace(path)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes((json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"))
    temporary.replace(path)


def canonical_url(value, host):
    try:
        p = urlsplit(text(value))
        if p.scheme not in {"http", "https"} or p.hostname not in {host, "www." + host} or p.username or p.password or p.port not in {None, 80, 443}:
            return None
        return urlunsplit(("https", host, p.path.rstrip("/"), "", ""))
    except ValueError:
        return None


def utc_timestamp(value):
    try:
        d = datetime.fromisoformat(text(value).replace("Z", "+00:00"))
        if d.tzinfo is None:
            return None
        return d.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None


def posted_date(label, collected_at):
    """Only day-resolution labels are estimated. Weeks/months remain unresolved."""
    value = fold(label)
    stamp = utc_timestamp(collected_at)
    if not stamp:
        return None, "unknown"
    anchor = datetime.fromisoformat(stamp).astimezone(VIETNAM).date()
    value = re.sub(r"^dang\s+", "", value)
    if value in {"hom nay", "today"}:
        return anchor.isoformat(), "relative_day"
    if value in {"hom qua", "yesterday"}:
        return (anchor - timedelta(days=1)).isoformat(), "relative_day"
    match = re.fullmatch(r"(\d+)\s+ngay truoc", value)
    if match:
        return (anchor - timedelta(days=int(match[1]))).isoformat(), "relative_day"
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat(), "source_day"
        except ValueError:
            pass
    return None, "relative_coarse" if re.search(r"tuan|thang|nam", value) else "unknown"


def group_identifier(prefix, values):
    value = json.dumps([encoded(x) for x in values], ensure_ascii=False, separators=(",", ":"))
    return prefix + hashlib.sha256(value.encode("utf-8")).hexdigest()[:20]


def signature_value(row, field):
    """Canonical numeric equality; source geographic labels are never remapped."""
    if field in {'area_m2', 'bedrooms', 'bathrooms'}:
        value = decimal(row.get(field))
        return format(value.normalize(), 'f') if value is not None and value > 0 else ''
    return fold(row.get(field))


def _connected_duplicates(rows, id_field, signature_fields, optional_fields, prefix):
    """Connected source identities plus compatible, exact attribute evidence.

    Optional missingness is not a mismatch. Conflicting known values prevent a
    missing record from bridging incompatible cohorts through a weak signature.
    Strong ID/URL identity is always preserved, including conflicting versions.
    """
    if not optional_fields <= set(signature_fields):
        raise ValueError('Optional duplicate fields must belong to the signature')
    required = [f for f in signature_fields if f not in optional_fields]
    if not required:
        raise ValueError('Duplicate grouping needs required evidence fields')
    optional = sorted(optional_fields)
    identities, urls, candidates = defaultdict(list), defaultdict(list), defaultdict(list)
    parent = list(range(len(rows)))
    incomplete, ambiguous_blocks, ambiguous_rows = 0, 0, set()
    core_keys = []
    edge_counts = Counter()

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def link(indices, evidence):
        if len(indices) < 2:
            return
        first = indices[0]
        for i in indices[1:]:
            left, right = find(first), find(i)
            if left != right:
                parent[right] = left
        edge_counts[evidence] += len(indices) - 1

    for i, row in enumerate(rows):
        if text(row.get(id_field)):
            identities[(row['source'], row[id_field])].append(i)
        if row.get('canonical_url'):
            urls[row['canonical_url']].append(i)
        key = tuple(signature_value(row, f) for f in required)
        core_keys.append(key if all(key) else None)
        if all(key):
            candidates[key].append(i)
        else:
            incomplete += 1

    for groups, flag in [(identities, 'duplicate_id'), (urls, 'duplicate_url')]:
        for indices in groups.values():
            if len(indices) < 2:
                continue
            link(indices, flag)
            payloads = {json.dumps({k: encoded(v) for k, v in rows[i].items()
                                   if k not in {'input_row', 'record_id', 'duplicate_group_id', 'flags', 'hard', 'review'}},
                                  sort_keys=True) for i in indices}
            for i in indices:
                rows[i]['review' if len(payloads) > 1 else 'flags'].add(
                    flag + ('_conflict' if len(payloads) > 1 else '_exact'))
            if len(payloads) == 1:
                for i in indices[1:]:
                    rows[i]['hard'].add('exact_duplicate_record')

    for indices in candidates.values():
        if len(indices) < 2:
            continue
        known = [{signature_value(rows[i], f) for i in indices if signature_value(rows[i], f)}
                 for f in optional]
        if any(len(values) > 1 for values in known):
            ambiguous_blocks += 1
            ambiguous_rows.update(indices)
            cohorts = defaultdict(list)
            for i in indices:
                rows[i]['review'].add('duplicate_signature_ambiguous')
                cohorts[tuple(signature_value(rows[i], f) for f in optional)].append(i)
            for cohort in cohorts.values():
                link(cohort, 'compatible_signature')
        else:
            link(indices, 'compatible_signature')

    components = defaultdict(list)
    for i in range(len(rows)):
        components[find(i)].append(i)
    suspected_groups, suspected_rows, bridged = 0, 0, 0
    for indices in components.values():
        members = sorted({(rows[i]['source'], text(rows[i].get(id_field))) for i in indices})
        if len(members) == 1 and members[0][1]:
            group = group_identifier(prefix, members[0])
        else:
            # Sorted source identities make groups independent of CSV row order.
            # A membership change belongs to a new dataset version and may change ID.
            tokens = sorted({json.dumps([rows[i]['source'], text(rows[i].get(id_field))
                                         or rows[i].get('canonical_url') or rows[i]['record_id']],
                                        ensure_ascii=False, separators=(',', ':')) for i in indices})
            group = group_identifier(prefix + 'split_v1_', tokens)
        for i in indices:
            rows[i]['duplicate_group_id'] = group
        if len(members) > 1:
            suspected_groups += 1
            suspected_rows += len(indices)
            for i in indices:
                rows[i]['review'].add('suspected_same_entity')
        if len({core_keys[i] for i in indices if core_keys[i] is not None}) > 1:
            bridged += 1
        if any(len({signature_value(rows[i], f) for i in indices if signature_value(rows[i], f)}) > 1
               for f in optional):
            for i in indices:
                rows[i]['review'].add('duplicate_group_attribute_conflict')
    return {'duplicate_id_extra_rows': sum(len(v) - 1 for v in identities.values()),
            'duplicate_url_extra_rows': sum(len(v) - 1 for v in urls.values()),
            'suspected_entity_groups': suspected_groups, 'suspected_entity_rows': suspected_rows,
            'split_group_count': len(components), 'max_split_group_rows': max(map(len, components.values()), default=0),
            'incomplete_signature_rows': incomplete, 'ambiguous_signature_blocks': ambiguous_blocks,
            'ambiguous_signature_rows': len(ambiguous_rows), 'bridged_groups': bridged,
            'evidence_links': dict(sorted(edge_counts.items())),
            'required_signature_fields': required, 'optional_signature_fields': optional,
            'split_group_column': 'duplicate_group_id', 'grouping_version': 'housing-connected-v1'}


def duplicates(rows, id_field, signature_fields, prefix, optional_signature_fields=None):
    """No fuzzy/attribute group is silently deleted. Only identical payload repeats are excluded."""
    if optional_signature_fields is not None:
        return _connected_duplicates(rows, id_field, signature_fields, set(optional_signature_fields), prefix)
    identities, urls, candidates = defaultdict(list), defaultdict(list), defaultdict(list)
    for index, row in enumerate(rows):
        identities[(row["source"], row[id_field])].append(index)
        if row.get("canonical_url"):
            urls[row["canonical_url"]].append(index)
        key = tuple(fold(row.get(k)) for k in signature_fields)
        if all(key):
            candidates[key].append(index)
        row["duplicate_group_id"] = group_identifier(prefix, [row["source"], row[id_field]])
    for groups, flag in [(identities, "duplicate_id"), (urls, "duplicate_url")]:
        for key, indices in groups.items():
            if len(indices) > 1:
                # Conflicting repeats are held for review; no arbitrary winner.
                payloads = {json.dumps({k: encoded(v) for k, v in rows[i].items()
                                       if k not in {"input_row", "record_id", "duplicate_group_id", "flags", "hard", "review"}}, sort_keys=True)
                            for i in indices}
                for i in indices:
                    if len(payloads) > 1:
                        rows[i]["review"].add(flag + "_conflict")
                    else:
                        rows[i]["flags"].add(flag + "_exact")
                if len(payloads) == 1:
                    for i in indices[1:]:
                        rows[i]["hard"].add("exact_duplicate_record")
    candidate_groups = 0
    for key, indices in candidates.items():
        if len({(rows[i]['source'], rows[i][id_field]) for i in indices}) > 1:
            candidate_groups += 1
            group = group_identifier(prefix + "suspect_", key)
            for i in indices:
                rows[i]["duplicate_group_id"] = group
                rows[i]["review"].add("suspected_same_entity")
    return {"duplicate_id_extra_rows": sum(len(v) - 1 for v in identities.values()),
            "duplicate_url_extra_rows": sum(len(v) - 1 for v in urls.values()),
            "suspected_entity_groups": candidate_groups,
            "suspected_entity_rows": sum(len(v) for v in candidates.values()
                                         if len({(rows[i]['source'], rows[i][id_field]) for i in v}) > 1)}


def finalize(rows):
    for row in rows:
        hard, review, flags = row.pop("hard"), row.pop("review"), row.pop("flags")
        row["status"] = "excluded" if hard else "review" if review else "accepted"
        row["primary_reason"] = sorted(hard)[0] if hard else sorted(review)[0] if review else "accepted"
        row["reason_codes"] = ";".join(sorted(hard | review))
        row["quality_flags"] = ";".join(sorted(flags | hard | review))
    return rows


def profile(rows, columns):
    missing = {k: sum(r.get(k) is None or str(r.get(k, '')).strip() == '' for r in rows) for k in columns}
    unknown = {k: sum(r.get(k) == 'unknown' for r in rows) for k in columns}
    return {'rows': len(rows), 'missing': missing, 'unknown': unknown,
            'missing_rate': {k: round(v / len(rows), 6) if rows else None for k, v in missing.items()}}


def coverage(rows, field):
    result = {}
    for group in sorted({encoded(r.get(field)) or 'unknown' for r in rows}):
        subset = [r for r in rows if (encoded(r.get(field)) or 'unknown') == group]
        statuses = Counter(r['status'] for r in subset)
        result[group] = {'raw': len(subset), 'accepted': statuses['accepted'], 'review': statuses['review'],
                         'excluded': statuses['excluded'], 'retention_rate': round(statuses['accepted'] / len(subset), 6),
                         'primary_reasons': dict(sorted(Counter(r['primary_reason'] for r in subset).items()))}
    return result


def dataset_report(raw, rows, raw_columns, columns, group_field, duplicate_summary):
    return {"before": profile(raw, raw_columns), "after_all": profile(rows, columns),
            "after_accepted": profile([r for r in rows if r["status"] == "accepted"], columns),
            "status_counts": dict(Counter(r["status"] for r in rows)),
            "primary_reasons": dict(Counter(r["primary_reason"] for r in rows)),
            "flag_counts_overlapping": dict(Counter(f for r in rows for f in r["quality_flags"].split(";") if f)),
            'coverage': coverage(rows, group_field), 'coverage_dimension': group_field,
            'status_rates': {k: round(sum(r['status'] == k for r in rows) / len(rows), 6) if rows else None
                             for k in ['accepted', 'review', 'excluded']},
            'duplicates': duplicate_summary}

