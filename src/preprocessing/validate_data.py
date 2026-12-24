"""Independent checks of serialized deliverables, row lineage, units and reconciliation."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .common import ROOT, decimal, read_csv, sha256, signature_value
from .release import verify_manifest


def check_housing_split_groups(rows):
    """Validate the M3/M5 contract on exported records, without assigning groups."""
    errors, identities, urls, blocks, groups = [], defaultdict(set), defaultdict(set), defaultdict(list), defaultdict(list)
    for row in rows:
        group = row.get('duplicate_group_id', '')
        if not group:
            errors.append('housing: missing split group ID')
        if row.get('listing_id'):
            identities[(row['source'], row['listing_id'])].add(group)
        if row.get('canonical_url'):
            urls[row['canonical_url']].add(group)
        key = tuple(signature_value(row, f) for f in ['title', 'district_normalized', 'ward_normalized', 'area_m2'])
        if all(key):
            blocks[key].append(row)
        groups[group].append(row)
    if any(len(v) > 1 for v in identities.values()):
        errors.append('housing: source identity split across groups')
    if any(len(v) > 1 for v in urls.values()):
        errors.append('housing: canonical URL split across groups')
    ambiguous_keys = set()
    for key, block in blocks.items():
        known = {signature_value(r, 'bedrooms') for r in block if signature_value(r, 'bedrooms')}
        if len(known) <= 1:
            if len({r['duplicate_group_id'] for r in block}) > 1:
                errors.append('housing: compatible duplicate signature split across groups')
        else:
            ambiguous_keys.add(key)
            cohorts = defaultdict(set)
            for row in block:
                cohorts[signature_value(row, 'bedrooms')].add(row['duplicate_group_id'])
                if row['status'] == 'accepted' or 'duplicate_signature_ambiguous' not in row['reason_codes'].split(';'):
                    errors.append('housing: ambiguous duplicate signature not held')
            if any(len(v) > 1 for v in cohorts.values()):
                errors.append('housing: compatible room cohort split across groups')
    for members in groups.values():
        if len({(r['source'], r['listing_id']) for r in members}) > 1:
            if any(r['status'] == 'accepted' or 'suspected_same_entity' not in r['reason_codes'].split(';') for r in members):
                errors.append('housing: suspected entity group not held')
        # Every claimed group must be connected by permitted evidence. This also
        # rejects accidentally assigning a single group to unrelated review rows.
        if len(members) > 1:
            buckets, row_keys = defaultdict(set), []
            for i, row in enumerate(members):
                keys = []
                if row.get('listing_id'):
                    keys.append(('id', row['source'], row['listing_id']))
                if row.get('canonical_url'):
                    keys.append(('url', row['canonical_url']))
                core = tuple(signature_value(row, f) for f in ['title', 'district_normalized', 'ward_normalized', 'area_m2'])
                if all(core):
                    keys.append(('signature',) + core + ((signature_value(row, 'bedrooms'),) if core in ambiguous_keys else ()))
                row_keys.append(keys)
                for key in keys:
                    buckets[key].add(i)
            pending, visited, used_keys = [0], set(), set()
            while pending:
                i = pending.pop()
                if i in visited:
                    continue
                visited.add(i)
                for key in row_keys[i]:
                    if key not in used_keys:
                        used_keys.add(key)
                        pending.extend(buckets[key] - visited)
            if len(visited) != len(members):
                errors.append('housing: unrelated records merged into one split group')
    return errors


def check_dataset(name, all_rows, clean_rows, withheld, expected_count):
    errors = []
    def require(condition, message):
        if not condition:
            errors.append(name + ': ' + message)
    require(len(all_rows) == expected_count, 'annotated count differs from input')
    keys = [r['input_row'] for r in all_rows]
    require(len(keys) == len(set(keys)), 'input row lineage duplicated')
    require(set(keys) == {str(i) for i in range(2, expected_count + 2)}, 'input row lineage missing')
    require({r['input_row'] for r in clean_rows}.isdisjoint({r['input_row'] for r in withheld}), 'accepted and withheld overlap')
    require(len(clean_rows) + len(withheld) == len(all_rows), 'partition count mismatch')
    by_key = {r['input_row']: r for r in all_rows}
    require(all(by_key.get(r['input_row']) == r for r in clean_rows + withheld), 'partition payload differs from annotated')
    require(all(r['status'] == 'accepted' for r in clean_rows), 'non-accepted row in clean file')
    require(all(r['status'] in {'excluded', 'review'} for r in withheld), 'accepted row in withheld file')
    ids, urls = [], []
    for row in all_rows:
        status = row['status']
        require(status in {'accepted', 'excluded', 'review'}, 'invalid status')
        require((status == 'accepted') == (row['reason_codes'] == ''), 'status/reasons inconsistent')
        require(row['primary_reason'] == 'accepted' if status == 'accepted' else row['primary_reason'] in row['reason_codes'].split(';'), 'primary reason absent')
        boolean_fields = ['detail_available'] if name == 'housing' else [
            'is_hanoi', 'is_multi_location', 'is_entry_level', 'is_eligible',
            'is_initial_year_reference', 'has_salary_label', 'needs_review',
            'experience_min_inclusive', 'experience_max_inclusive', 'salary_min_inclusive', 'salary_max_inclusive']
        for field in boolean_fields:
            require(row.get(field, '') in {'', 'true', 'false'}, 'invalid nullable boolean: ' + field)
        numeric_fields = ['price_vnd', 'area_m2', 'price_per_m2_million', 'bedrooms', 'bathrooms'] if name == 'housing' else [
            'experience_min_months', 'experience_max_months', 'salary_min', 'salary_max',
            'salary_min_vnd_month', 'salary_max_vnd_month', 'salary_avg_vnd_month']
        for field in numeric_fields:
            require(row.get(field, '') == '' or decimal(row[field]) is not None, 'invalid nullable decimal: ' + field)
        if name == 'housing':
            for field in ['bedrooms', 'bathrooms']:
                value = decimal(row.get(field))
                require(value is None or value == value.to_integral_value(), 'non-integer room count')
        elif row.get('is_entry_level') == 'true':
            lower = decimal(row.get('experience_min_months'))
            require(lower is not None and (lower < 12 or lower == 12 and row.get('experience_min_inclusive') == 'true'), 'entry-level boundary violation')
        if name == 'salary':
            expected_keep = row['is_hanoi'] != 'false' and row['has_salary_label'] == 'true'
            require((status == 'accepted') == expected_keep, 'salary retention must use only location and salary label')
            require(row['is_eligible'] == str(expected_keep).lower(), 'eligibility differs from retention')
            require(row['is_initial_year_reference'] == row['is_entry_level'], 'initial-year annotation differs')
            require((row['needs_review'] == 'true') == bool(row['review_flags']), 'review metadata inconsistent')
            require(set(row['reason_codes'].split(';')) - {''} <= {'outside_hanoi', 'missing_salary_label'}, 'unauthorized salary exclusion')
    for row in clean_rows:
        ids.append((row['source'], row['listing_id' if name == 'housing' else 'job_id']))
        urls.append(row['canonical_url'])
        if name == 'housing':
            require(bool(row['canonical_url']), 'missing canonical URL')
        stamp = row['collected_at' if name == 'housing' else 'collected_at_utc']
        try:
            if stamp:
                require(datetime.fromisoformat(stamp).utcoffset() is not None, 'naive timestamp')
            elif name == 'housing':
                require(False, 'missing timestamp')
        except ValueError:
            errors.append(name + ': invalid timestamp')
        if name == 'housing':
            price, area = decimal(row['price_vnd']), decimal(row['area_m2'])
            require(price is not None and price > 0 and area is not None and area > 0, 'invalid price or area')
            if price is not None and area is not None and area > 0:
                require(decimal(row['price_per_m2_million']) == (price / area / 10**6).quantize(Decimal('.01')), 'unit price inconsistent')
            require(bool(row['district_normalized']), 'missing district')
        else:
            require(row['is_eligible'] == 'true' and row['is_hanoi'] != 'false' and row['has_salary_label'] == 'true', 'ineligible job in clean')
            low, high = decimal(row['salary_min_vnd_month']), decimal(row['salary_max_vnd_month'])
            require(all(v is None or v >= 0 for v in [low, high]), 'negative salary bound')
            require(low is None or high is None or low <= high, 'inverted salary bounds')
            avg = decimal(row['salary_avg_vnd_month'])
            require(avg == (low + high) / 2 if low is not None and high is not None else avg is None, 'midpoint not consistent with bounds')
            if row['salary_currency'] != 'VND' or row['salary_period'] not in {'month', 'year'}:
                require(low is None and high is None and avg is None, 'unjustified monthly VND conversion')
    if name == 'housing':
        require(len(ids) == len(set(ids)), 'duplicate accepted ID')
        require(len(urls) == len(set(urls)), 'duplicate accepted URL')
        errors.extend(check_housing_split_groups(all_rows))
    return errors


def validate(output_dir, raw_counts, report=None, audit_dir=None, check_release=True, input_dir=None, policy_path=None):
    output_dir = Path(output_dir)
    audit_dir = Path(audit_dir) if audit_dir is not None else ROOT / 'reports/audit'
    errors, counts = [], {}
    for name, clean_name in [('housing', 'housing_clean'), ('salary', 'salary_clean')]:
        all_columns, all_rows = read_csv(audit_dir / (name + '_annotated.csv'))
        clean_columns, clean_rows = read_csv(output_dir / (clean_name + '.csv'))
        withheld_columns, withheld = read_csv(audit_dir / (name + '_withheld.csv'))
        dataset_name = 'housing' if name == 'housing' else 'salary'
        if all_columns != clean_columns or all_columns != withheld_columns:
            errors.append(dataset_name + ': partition schemas differ')
        if report is not None and all_columns != report.get('schema_columns', {}).get(dataset_name, all_columns):
            errors.append(dataset_name + ': schema differs from report')
        errors.extend(check_dataset(dataset_name, all_rows, clean_rows, withheld, raw_counts[dataset_name]))
        if report is not None:
            key = 'listing_id' if name == 'housing' else 'job_id'
            for finding in report.get('qa_findings', {}).get('applied', []):
                if finding['dataset'] != dataset_name:
                    continue
                matches = [r for r in all_rows if r[key] == finding['source_id']]
                if not matches:
                    errors.append(dataset_name + ': applied QA finding has no serialized record')
                for row in matches:
                    if not {'qa_evidence_recorded', finding['reason']} <= set(row['quality_flags'].split(';')):
                        errors.append(dataset_name + ': QA evidence/annotation missing from serialized record')
                    if finding['action'] == 'hold':
                        reasons = row['reason_codes'] if name == 'housing' else row['review_flags']
                        if finding['reason'] not in reasons.split(';') or name == 'housing' and row['status'] == 'accepted':
                            errors.append(dataset_name + ': QA hold not enforced')
        counts[dataset_name] = dict(Counter(r['status'] for r in all_rows))
        if report is not None:
            if counts[dataset_name] != report[dataset_name]['status_counts']:
                errors.append(dataset_name + ': status counts differ from report')
            if name == 'housing' and 'split_group_count' in report['housing']['duplicates']:
                observed = Counter(r['duplicate_group_id'] for r in all_rows)
                if len(observed) != report['housing']['duplicates']['split_group_count']:
                    errors.append('housing: split group count differs from report')
                if max(observed.values(), default=0) != report['housing']['duplicates']['max_split_group_rows']:
                    errors.append('housing: split group size differs from report')
    if report is not None:
        for filename, expected in report['output_sha256'].items():
            if sha256(output_dir / filename) != expected:
                errors.append('Output hash mismatch: ' + filename)
        for filename, expected in report['audit_sha256'].items():
            if sha256(audit_dir / filename) != expected:
                errors.append('Audit hash mismatch: ' + filename)
        if check_release:
            errors.extend(verify_manifest(output_dir, audit_dir.parent, report, input_dir, policy_path))
    return {'passed': not errors, 'errors': errors, 'status_counts': counts,
            'scope': 'Serialized schema, lineage, partition, numeric and accounting checks; no live-source factual certification.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data/processed')
    parser.add_argument('--report', type=Path, default=ROOT / 'reports/quality_report.json')
    parser.add_argument('--audit-dir', type=Path, help='Default: audit/ beside the quality report')
    parser.add_argument('--input-dir', type=Path, default=ROOT / 'data/raw')
    parser.add_argument('--policy', type=Path, default=ROOT / 'config/quality_policy.json')
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding='utf-8'))
        result = validate(args.output_dir, {'housing': report['housing']['before']['rows'], 'salary': report['salary']['before']['rows']}, report,
                          args.audit_dir or args.report.parent / 'audit', input_dir=args.input_dir, policy_path=args.policy)
        if args.output_dir.resolve() == (ROOT / 'data/processed').resolve():
            generated = args.report.parent / 'data_dictionary.md'
            if not (ROOT / 'data_dictionary.md').is_file() or (ROOT / 'data_dictionary.md').read_bytes() != generated.read_bytes():
                result['errors'].append('release: root dictionary differs from generated dictionary')
                result['passed'] = False
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = {'passed': False, 'errors': [str(exc)]}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

