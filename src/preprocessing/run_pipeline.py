"""Run the complete offline Data Quality & Integration workflow from frozen inputs."""

import argparse
import json
from pathlib import Path

from . import clean_housing, clean_salary
from .common import ROOT, read_csv, sha256, write_csv, write_json
from .reporting import markdown, qa_queue
from .schema import dictionary
from .validate_data import validate


def load_policy(path):
    value = json.loads(Path(path).read_text(encoding='utf-8'))
    if value['experience_match'] != 'nonempty_intersection' or value['experience_limit_months'] != 12:
        raise ValueError('Initial-year annotation uses intersection with 0-12 months; it does not filter salary rows')
    if value.get('salary_selection') != 'exclude_known_outside_hanoi_or_missing_salary_label':
        raise ValueError('Salary selection must use exactly the two user-authorized exclusions')
    if not all(value.get(key) is True for key in ['salary_keep_unknown_location', 'salary_keep_all_experience', 'salary_warnings_do_not_exclude']):
        raise ValueError('Salary v2 retains unknown locations, all experience levels and warning rows')
    if not (0 < value['housing_unit_price_review_min_million'] < value['housing_unit_price_review_max_million']):
        raise ValueError('Invalid unit-price review limits')
    if value['manual_qa_sample_per_dataset'] < 1:
        raise ValueError('QA sample must be positive')
    for name in ['accept_multi_location_hanoi', 'assume_salary_month_if_unspecified']:
        if not isinstance(value[name], bool):
            raise ValueError('Policy booleans must be JSON true/false')
    return value


def run(input_dir=ROOT / 'data/raw', output_dir=ROOT / 'data/processed', report_dir=ROOT / 'reports', policy_path=ROOT / 'config/quality_policy.json'):
    input_dir, output_dir, report_dir = [Path(x).resolve() for x in [input_dir, output_dir, report_dir]]
    # Reject overlap before opening any output. No writer may replace raw or source code.
    for destination in [output_dir, report_dir]:
        if destination == ROOT or destination in ROOT.parents or destination.is_relative_to(input_dir) or input_dir.is_relative_to(destination):
            raise ValueError('Output/report directories must be separate from raw and repository root')
    if output_dir == report_dir or output_dir.is_relative_to(report_dir) or report_dir.is_relative_to(output_dir):
        raise ValueError('Processed and report directories must not overlap')
    policy = load_policy(policy_path)
    manifest_path = input_dir / 'input_manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    expected = {'housing/housing_listings_raw.csv', 'housing/housing_details_sample.csv', 'jobs/jobs_topcv.csv'}
    if {x['path'] for x in manifest['files']} != expected or len(manifest['files']) != 3:
        raise ValueError('Manifest must identify exactly the three expected source CSV files')
    hashes = {}
    for item in manifest['files']:
        path = input_dir / item['path']
        hashes[item['path']] = sha256(path)
        if hashes[item['path']] != item['sha256']:
            raise ValueError('Raw snapshot changed: ' + item['path'])
    hc, raw_housing = read_csv(input_dir / 'housing/housing_listings_raw.csv', clean_housing.REQUIRED)
    _, details = read_csv(input_dir / 'housing/housing_details_sample.csv', ['listing_id', 'price_text', 'area_text'])
    sc, raw_salary = read_csv(input_dir / 'jobs/jobs_topcv.csv', clean_salary.REQUIRED)
    observed = {'housing/housing_listings_raw.csv': (hc, raw_housing),
                'housing/housing_details_sample.csv': read_csv(input_dir / 'housing/housing_details_sample.csv'),
                'jobs/jobs_topcv.csv': (sc, raw_salary)}
    for item in manifest['files']:
        columns, records = observed[item['path']]
        if 'rows' in item and item['rows'] != len(records) or 'columns' in item and item['columns'] != columns:
            raise ValueError('Manifest row count/header mismatch: ' + item['path'])
    housing, housing_columns, housing_report = clean_housing.clean(raw_housing, details, policy, hc)
    salary, salary_columns, salary_report = clean_salary.clean(raw_salary, policy, sc)
    if len(salary) != len(raw_salary) or any(any(row[k] != original[k] for k in sc) for row, original in zip(salary, raw_salary)):
        raise ValueError('Salary raw columns or row order were changed during annotation')
    files, audit_files = [], []
    audit_dir = report_dir / 'audit'
    for name, rows, columns in [('housing', housing, housing_columns), ('salary', salary, salary_columns)]:
        for suffix, subset in [('annotated', rows), ('clean', [r for r in rows if r['status'] == 'accepted']),
                               ('withheld', [r for r in rows if r['status'] != 'accepted'])]:
            filename = name + '_' + suffix + '.csv'
            destination = output_dir if suffix == 'clean' else audit_dir
            write_csv(destination / filename, subset, columns)
            (files if suffix == 'clean' else audit_files).append(filename)
    qa = qa_queue(housing, salary, policy, report_dir)
    report = {'schema_version': policy['schema_version'], 'policy': policy,
              'input_sha256': hashes, 'input_manifest_sha256': sha256(manifest_path),
              'rules_sha256': {p.name: sha256(p) for p in sorted(Path(__file__).parent.glob('*.py'))},
              'policy_sha256': sha256(policy_path),
              'output_sha256': {filename: sha256(output_dir / filename) for filename in files},
              'audit_sha256': {filename: sha256(audit_dir / filename) for filename in audit_files},
              'housing': housing_report, 'salary': salary_report, 'manual_qa': qa,
              'schema_columns': {'housing': housing_columns, 'salary': salary_columns},
              'unavailable_sources': manifest['unavailable_sources']}
    validation = validate(output_dir, {'housing': len(raw_housing), 'salary': len(raw_salary)}, report, audit_dir)
    report['validation'] = validation
    if not validation['passed']:
        raise ValueError('Output validation failed: ' + '; '.join(validation['errors'][:20]))
    for name, expected_hash in hashes.items():
        if sha256(input_dir / name) != expected_hash:
            raise ValueError('Input changed during pipeline execution: ' + name)
    write_json(report_dir / 'quality_report.json', report)
    (report_dir / 'data_quality.md').write_bytes(markdown(report).encode('utf-8'))
    (report_dir / 'data_dictionary.md').write_bytes(dictionary(housing_columns, salary_columns).encode('utf-8'))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, default=ROOT / 'data/raw')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data/processed')
    parser.add_argument('--report-dir', type=Path, default=ROOT / 'reports')
    parser.add_argument('--policy', type=Path, default=ROOT / 'config/quality_policy.json')
    args = parser.parse_args()
    try:
        report = run(args.input_dir, args.output_dir, args.report_dir, args.policy)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, str(exc) + '\n')
    print(json.dumps({name: report[name]['status_counts'] for name in ['housing', 'salary']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

