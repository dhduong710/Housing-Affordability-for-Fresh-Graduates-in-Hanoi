"""Independent checks of serialized deliverables, row lineage, units and reconciliation."""

import argparse
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .common import ROOT, decimal, read_csv, sha256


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
    return errors


def validate(output_dir, raw_counts, report=None, audit_dir=None):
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
        counts[dataset_name] = dict(Counter(r['status'] for r in all_rows))
        if report is not None:
            if counts[dataset_name] != report[dataset_name]['status_counts']:
                errors.append(dataset_name + ': status counts differ from report')
    if report is not None:
        for filename, expected in report['output_sha256'].items():
            if sha256(output_dir / filename) != expected:
                errors.append('Output hash mismatch: ' + filename)
        for filename, expected in report['audit_sha256'].items():
            if sha256(audit_dir / filename) != expected:
                errors.append('Audit hash mismatch: ' + filename)
    return {'passed': not errors, 'errors': errors, 'status_counts': counts,
            'scope': 'Serialized schema, lineage, partition, numeric and accounting checks; no live-source factual certification.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data/processed')
    parser.add_argument('--report', type=Path, default=ROOT / 'reports/quality_report.json')
    parser.add_argument('--audit-dir', type=Path, help='Default: audit/ beside the quality report')
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding='utf-8'))
    result = validate(args.output_dir, {'housing': report['housing']['before']['rows'], 'salary': report['salary']['before']['rows']}, report,
                      args.audit_dir or args.report.parent / 'audit')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

