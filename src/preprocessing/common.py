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


def duplicates(rows, id_field, signature_fields, prefix):
    """No fuzzy/attribute group is silently deleted. Only identical payload repeats are excluded."""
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
    return {"rows": len(rows), "missing": {k: sum(r.get(k) is None or str(r.get(k, "")).strip() == "" for r in rows) for k in columns}}


def dataset_report(raw, rows, raw_columns, columns, group_field, duplicate_summary):
    groups = sorted({encoded(r.get(group_field)) or "unknown" for r in rows})
    coverage = {}
    for group in groups:
        subset = [r for r in rows if (encoded(r.get(group_field)) or "unknown") == group]
        statuses = Counter(r["status"] for r in subset)
        coverage[group] = {"raw": len(subset), "accepted": statuses["accepted"], "review": statuses["review"], "excluded": statuses["excluded"], "retention_rate": round(statuses["accepted"] / len(subset), 6)}
    return {"before": profile(raw, raw_columns), "after_all": profile(rows, columns),
            "after_accepted": profile([r for r in rows if r["status"] == "accepted"], columns),
            "status_counts": dict(Counter(r["status"] for r in rows)),
            "primary_reasons": dict(Counter(r["primary_reason"] for r in rows)),
            "flag_counts_overlapping": dict(Counter(f for r in rows for f in r["quality_flags"].split(";") if f)),
            "coverage": coverage, "duplicates": duplicate_summary}

