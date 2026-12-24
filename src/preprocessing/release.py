"""Deterministic dataset handoff metadata, separate from source verification."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from .common import sha256

MANIFEST_NAME = 'dataset_manifest.json'


def check_frozen_inputs(output_dir, version, input_hashes, input_manifest_hash, policy_hash, code_hashes, qa_hash):
    """Fail before any writes if a frozen version is reused for changed inputs."""
    path = Path(output_dir) / MANIFEST_NAME
    if not path.exists():
        return
    old = json.loads(path.read_text(encoding='utf-8'))
    if old.get('dataset_version') != version:
        return
    current = {'input_sha256': input_hashes, 'input_manifest_sha256': input_manifest_hash,
               'policy_sha256': policy_hash, 'code_sha256': code_hashes}
    if any(old.get(k) != value for k, value in current.items()) or old.get('source_qa', {}).get('findings_sha256') != qa_hash:
        raise ValueError('Frozen dataset version has changed inputs/code/policy/QA; increase dataset_version before rebuilding')


def build_manifest(report, dictionary_text):
    findings = report['qa_findings']
    return {
        'format_version': 1,
        'python_min_version': '3.11',
        'dataset_version': report['policy']['dataset_version'],
        'schema_version': report['schema_version'], 'rules_version': report['rules_version'],
        'housing_grouping_version': report['housing']['duplicates'].get('grouping_version'),
        'input_manifest_sha256': report['input_manifest_sha256'], 'input_sha256': report['input_sha256'],
        'policy_sha256': report['policy_sha256'], 'code_sha256': report['rules_sha256'],
        'dictionary_sha256': hashlib.sha256(dictionary_text.encode('utf-8')).hexdigest(),
        'datasets': {name: {'filename': name + '_clean.csv', 'rows': report[name]['after_accepted']['rows'],
                            'columns': report['schema_columns'][name],
                            'sha256': report['output_sha256'][name + '_clean.csv'],
                            'status_counts': report[name]['status_counts']}
                     for name in ['housing', 'salary']},
        'source_qa': {'findings_version': findings.get('version'), 'findings_sha256': findings.get('sha256'),
                      'applied_findings': len(findings['applied']),
                      'evidence_status_counts': dict(sorted(Counter(f['review_status'] for f in findings['applied']).items())),
                      'fully_source_verified': False,
                      'note': 'Applied findings are holds/annotations, not complete source certification. '
                              'Generated pending QA queues are not completed reviews.'},
        'csv_validation_passed': report['validation']['passed'],
        'handoff_contract': {'housing_split_group': 'duplicate_group_id', 'group_is_feature': False,
                             'salary_selection': report['policy']['salary_selection'],
                             'administrative_reference': report['policy']['administrative_reference'],
                             'report_artifacts_are_regenerable_and_gitignored': True},
    }


def verify_manifest(output_dir, report_dir, report, input_dir=None, policy_path=None):
    errors = []
    output_dir, report_dir = Path(output_dir), Path(report_dir)
    path = output_dir / MANIFEST_NAME
    dictionary_path = report_dir / 'data_dictionary.md'
    if not path.is_file():
        return ['release: dataset manifest missing']
    if not dictionary_path.is_file():
        return ['release: generated dictionary missing']
    try:
        actual = json.loads(path.read_text(encoding='utf-8'))
        expected = build_manifest(report, dictionary_path.read_text(encoding='utf-8'))
    except (ValueError, KeyError, TypeError) as exc:
        return ['release: invalid manifest/report: ' + str(exc)]
    if actual != expected:
        errors.append('release: manifest differs from data/schema/policy/QA report')
    if actual.get('dictionary_sha256') != sha256(dictionary_path):
        errors.append('release: dictionary bytes differ from manifest')
    if report.get('release_manifest_sha256') != sha256(path):
        errors.append('release: manifest SHA256 differs from report')
    current_code = {p.name: sha256(p) for p in sorted(Path(__file__).parent.glob('*.py'))}
    if current_code != report['rules_sha256']:
        errors.append('release: preprocessing code changed; regenerate release')
    for filename, expected_hash in report['output_sha256'].items():
        if filename not in {'housing_clean.csv', 'salary_clean.csv'} or sha256(output_dir / filename) != expected_hash:
            errors.append('release: dataset hash mismatch: ' + filename)
    for filename, expected_hash in report.get('supporting_report_sha256', {}).items():
        if Path(filename).name != filename or not (report_dir / filename).is_file() or sha256(report_dir / filename) != expected_hash:
            errors.append('release: supporting report hash mismatch: ' + filename)
    if input_dir is not None:
        input_dir = Path(input_dir)
        if sha256(input_dir / 'input_manifest.json') != report['input_manifest_sha256']:
            errors.append('release: input manifest changed')
        allowed = {'housing/housing_listings_raw.csv', 'housing/housing_details_sample.csv', 'jobs/jobs_topcv.csv'}
        if set(report['input_sha256']) != allowed:
            errors.append('release: unexpected raw input set')
        else:
            for name, expected_hash in report['input_sha256'].items():
                if sha256(input_dir / name) != expected_hash:
                    errors.append('release: raw input changed: ' + name)
    if policy_path is not None:
        policy_path = Path(policy_path)
        if sha256(policy_path) != report['policy_sha256']:
            errors.append('release: policy changed; regenerate release')
        policy = json.loads(policy_path.read_text(encoding='utf-8'))
        findings_path = policy.get('qa_findings_file')
        if findings_path:
            source_path = policy_path.resolve().parent / findings_path
            actual_hash = sha256(source_path)
            if actual_hash != report['qa_findings']['sha256']:
                errors.append('release: QA findings changed; regenerate release')
            source_document = json.loads(source_path.read_text(encoding='utf-8'))
            if source_document.get('findings') != report['qa_findings']['applied']:
                errors.append('release: applied QA findings differ from source input')
    return errors
