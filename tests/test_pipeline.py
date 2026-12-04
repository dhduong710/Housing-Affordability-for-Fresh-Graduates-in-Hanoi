import json
import shutil
import uuid
import unittest
from pathlib import Path

from src.preprocessing.common import ROOT, read_csv, sha256, write_csv, write_json
from src.preprocessing.run_pipeline import run
from src.preprocessing.validate_data import validate
from src.preprocessing.release import MANIFEST_NAME, build_manifest
from tests.test_cleaning import housing, job


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temporary_root = (ROOT / 'tmp/tests').resolve()
        temporary_root.mkdir(parents=True, exist_ok=True)
        # Inherit workspace ACLs. Windows Python's mode-0700 mkdtemp ACL can
        # exclude the sandbox account even inside a writable directory.
        self.root = temporary_root / ('case-' + uuid.uuid4().hex)
        self.root.mkdir()
        self.assertTrue(self.root.resolve().is_relative_to(temporary_root))
        self.raw, self.output, self.reports = [self.root / n for n in ['raw', 'processed', 'reports']]
        self.policy = self.root / 'quality_policy.json'
        config = json.loads((ROOT / 'config/quality_policy.json').read_text(encoding='utf-8'))
        config.pop('qa_findings_file', None)  # Synthetic inputs have their own snapshot.
        write_json(self.policy, config)
        records = [('housing/housing_listings_raw.csv', [housing('1'), housing('2', title='Tin không có giá', price_text='Giá thỏa thuận')]),
                   ('housing/housing_details_sample.csv', [dict(housing('1'), project_name='Dự án mẫu', detail_bathrooms_text='2')]),
                   ('jobs/jobs_topcv.csv', [job('1'), job('2', experience='2 năm'), job('3', salary_text='Thoả thuận')])]
        files = []
        for filename, rows in records:
            path = self.raw / filename
            write_csv(path, rows, list(rows[0]))
            files.append({'path': filename, 'sha256': sha256(path)})
        write_json(self.raw / 'input_manifest.json', {'files': files, 'unavailable_sources': ['bank_loans', 'rental', 'financial_assumptions']})

    def tearDown(self):
        self.assertTrue(self.root.resolve().is_relative_to((ROOT / 'tmp/tests').resolve()))
        shutil.rmtree(self.root)

    def test_end_to_end_reconciles_preserves_raw_and_is_byte_reproducible(self):
        before = {str(p): p.read_bytes() for p in self.raw.rglob('*') if p.is_file()}
        report = run(self.raw, self.output, self.reports, self.policy)
        self.assertTrue(report['validation']['passed'])
        artifacts = {str(p.relative_to(self.root)): p.read_bytes() for directory in [self.output, self.reports] for p in directory.rglob('*') if p.is_file()}
        run(self.raw, self.output, self.reports, self.policy)
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.raw.rglob('*') if p.is_file()})
        self.assertEqual(artifacts, {str(p.relative_to(self.root)): p.read_bytes() for directory in [self.output, self.reports] for p in directory.rglob('*') if p.is_file()})
        self.assertEqual(report['housing']['status_counts'], {'accepted': 1, 'excluded': 1})
        self.assertEqual(report['salary']['status_counts'], {'accepted': 2, 'excluded': 1})

    def test_input_hash_tamper_fails_before_creating_outputs(self):
        path = self.raw / 'jobs/jobs_topcv.csv'
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'Raw snapshot changed'):
            run(self.raw, self.output, self.reports, self.policy)
        self.assertFalse(self.output.exists())

    def qa_document(self):
        manifest = json.loads((self.raw / 'input_manifest.json').read_text(encoding='utf-8'))
        return {'version': 'test-qa-v1', 'snapshot_sha256': {f['path']: f['sha256'] for f in manifest['files']},
                'sources': [{'id': 'QA', 'title': 'Test evidence', 'document_name': 'test.txt', 'sha256': 'a' * 64}],
                'findings': [{'finding_id': 'QA-1', 'dataset': 'housing', 'source_id': '1',
                              'evidence_source': 'QA', 'locator': 'record 1', 'observed_on': '2026-12-01',
                              'snapshot_relation': 'later_observation', 'review_status': 'provisional',
                              'action': 'hold', 'reason': 'qa_sale_price_unconfirmed', 'notes': 'Historical price not replaced.'}]}

    def enable_qa(self, document):
        write_json(self.root / 'qa_findings.json', document)
        config = json.loads(self.policy.read_text(encoding='utf-8'))
        config['qa_findings_file'] = 'qa_findings.json'
        write_json(self.policy, config)

    def test_d1_snapshot_bound_qa_is_applied_and_reported_reproducibly(self):
        self.enable_qa(self.qa_document())
        report = run(self.raw, self.output, self.reports, self.policy)
        self.assertEqual(report['housing']['status_counts'], {'review': 1, 'excluded': 1})
        self.assertEqual(report['qa_findings']['sha256'], sha256(self.root / 'qa_findings.json'))
        _, annotated = read_csv(self.reports / 'audit/housing_annotated.csv')
        self.assertEqual(annotated[0]['price_vnd'], '5000000000')
        self.assertEqual(annotated[0]['collected_at_utc'], '2026-11-04T10:00:00+00:00')
        before = (self.reports / 'quality_report.json').read_bytes()
        run(self.raw, self.output, self.reports, self.policy)
        self.assertEqual(before, (self.reports / 'quality_report.json').read_bytes())

    def test_d1_wrong_snapshot_or_unknown_qa_id_fails_before_outputs(self):
        for mutation in ['snapshot', 'id']:
            document = self.qa_document()
            if mutation == 'snapshot':
                document['snapshot_sha256']['housing/housing_listings_raw.csv'] = 'b' * 64
            else:
                document['findings'][0]['source_id'] = '999'
            self.enable_qa(document)
            with self.assertRaises(ValueError):
                run(self.raw, self.output, self.reports, self.policy)
            self.assertFalse(self.output.exists())

    def test_d1_qa_cannot_accept_rows_or_supply_unreviewed_value_overrides(self):
        for mutation in ['accept', 'override', 'evidence', 'duplicate']:
            document = self.qa_document()
            finding = document['findings'][0]
            if mutation == 'accept':
                finding['action'] = 'accept'
            elif mutation == 'override':
                finding['price_vnd'] = '70000000000'
            elif mutation == 'evidence':
                finding['notes'] = ''
            else:
                document['findings'].append(dict(finding))
            self.enable_qa(document)
            with self.assertRaises(ValueError):
                run(self.raw, self.output, self.reports, self.policy)
            self.assertFalse(self.output.exists())

    def test_d1_validator_detects_removed_source_qa_evidence(self):
        self.enable_qa(self.qa_document())
        report = run(self.raw, self.output, self.reports, self.policy)
        audit_path = self.reports / 'audit/housing_annotated.csv'
        columns, rows = read_csv(audit_path)
        rows[0]['quality_flags'] = ''
        write_csv(audit_path, rows, columns)
        result = validate(self.output, {'housing': 2, 'salary': 3}, report, self.reports / 'audit')
        self.assertFalse(result['passed'])
        self.assertTrue(any('QA evidence/annotation missing' in e for e in result['errors']))

    def test_overlapping_output_is_rejected_without_touching_raw(self):
        with self.assertRaisesRegex(ValueError, 'separate'):
            run(self.raw, self.raw / 'output', self.reports, self.policy)

    def test_malformed_csv_is_rejected(self):
        path = self.root / 'broken.csv'
        path.write_text('a,b\n1,2,3\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Malformed CSV'):
            read_csv(path)
        path.write_text('a,a\n1,2\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'headers'):
            read_csv(path)

    def test_serialized_corruption_is_detected(self):
        report = run(self.raw, self.output, self.reports, self.policy)
        path = self.output / 'salary_clean.csv'
        columns, rows = read_csv(path)
        rows[0]['salary_avg_vnd_month'] = '999'
        write_csv(path, rows, columns)
        result = validate(self.output, {'housing': 2, 'salary': 3}, report, self.reports / 'audit')
        self.assertFalse(result['passed'])
        self.assertTrue(any('midpoint' in x for x in result['errors']))
        self.assertTrue(any('hash mismatch' in x for x in result['errors']))

    def test_d3_manifest_binds_outputs_schema_and_preserves_external_root_dictionary(self):
        root_dictionary = (ROOT / 'data_dictionary.md').read_bytes()
        report = run(self.raw, self.output, self.reports, self.policy)
        manifest = json.loads((self.output / MANIFEST_NAME).read_text(encoding='utf-8'))
        self.assertEqual(manifest['dataset_version'], report['policy']['dataset_version'])
        self.assertEqual(manifest['datasets']['housing']['rows'], 1)
        self.assertEqual(manifest['datasets']['salary']['rows'], 2)
        self.assertEqual(manifest['datasets']['housing']['sha256'], sha256(self.output / 'housing_clean.csv'))
        self.assertEqual(manifest['datasets']['salary']['columns'], report['schema_columns']['salary'])
        self.assertFalse(manifest['source_qa']['fully_source_verified'])
        self.assertEqual((ROOT / 'data_dictionary.md').read_bytes(), root_dictionary)
        self.assertTrue(validate(self.output, {'housing':2,'salary':3}, report, self.reports / 'audit',
                                 input_dir=self.raw, policy_path=self.policy)['passed'])

    def test_d3_summaries_reconcile_and_unknown_is_not_a_blank_value(self):
        self.enable_qa(self.qa_document())
        report = run(self.raw, self.output, self.reports, self.policy)
        for filename in ['quality_by_reason.csv', 'quality_by_region.csv']:
            _, rows = read_csv(self.reports / filename)
            for name, expected in [('housing',2),('salary',3)]:
                self.assertEqual(sum(int(r['rows']) for r in rows if r['dataset']==name), expected)
        _, applications = read_csv(self.reports / 'qa_application_log.csv')
        self.assertEqual(len(applications), 1)
        self.assertEqual(applications[0]['evidence_status'], 'provisional')
        self.assertEqual(applications[0]['output_status'], 'review')
        self.assertEqual(report['salary']['after_accepted']['unknown']['industry'], 2)
        self.assertEqual(report['salary']['after_accepted']['missing']['industry'], 0)
        self.assertEqual(report['housing']['after_all']['missing_rate']['price_vnd'], .5)
        self.assertEqual(report['housing']['after_accepted']['missing_rate']['price_vnd'], None)
        self.assertEqual(report['salary']['coverage_by_location']['confirmed_hanoi']['raw'], 3)

    def test_d3_missing_or_tampered_release_manifest_is_rejected(self):
        report = run(self.raw, self.output, self.reports, self.policy)
        path = self.output / MANIFEST_NAME
        document = json.loads(path.read_text(encoding='utf-8'))
        document['dataset_version'] = 'wrong-release'
        write_json(path, document)
        result = validate(self.output, {'housing':2,'salary':3}, report, self.reports / 'audit')
        self.assertTrue(any('manifest differs' in e for e in result['errors']))
        path.unlink()
        result = validate(self.output, {'housing':2,'salary':3}, report, self.reports / 'audit')
        self.assertTrue(any('manifest missing' in e for e in result['errors']))

    def test_d3_supporting_qa_log_tamper_is_detected(self):
        report = run(self.raw, self.output, self.reports, self.policy)
        path = self.reports / 'qa_application_log.csv'
        path.write_bytes(path.read_bytes() + b'changed\n')
        result = validate(self.output, {'housing':2,'salary':3}, report, self.reports / 'audit')
        self.assertTrue(any('supporting report hash mismatch' in e for e in result['errors']))

    def test_d3_independent_validation_detects_raw_and_policy_changes(self):
        report = run(self.raw, self.output, self.reports, self.policy)
        for path, message in [(self.policy, 'policy changed'),
                              (self.raw / 'jobs/jobs_topcv.csv', 'raw input changed')]:
            original = path.read_bytes()
            path.write_bytes(original + b'\n')
            result = validate(self.output, {'housing':2,'salary':3}, report, self.reports / 'audit',
                              input_dir=self.raw, policy_path=self.policy)
            self.assertTrue(any(message in e for e in result['errors']))
            path.write_bytes(original)

    def test_d3_current_code_is_checked_even_if_manifest_and_report_agree(self):
        report = run(self.raw, self.output, self.reports, self.policy)
        report['rules_sha256']['parsers.py'] = 'b' * 64
        dictionary_text = (self.reports / 'data_dictionary.md').read_text(encoding='utf-8')
        write_json(self.output / MANIFEST_NAME, build_manifest(report, dictionary_text))
        report['release_manifest_sha256'] = sha256(self.output / MANIFEST_NAME)
        result = validate(self.output, {'housing':2,'salary':3}, report, self.reports / 'audit')
        self.assertTrue(any('code changed' in e for e in result['errors']))

    def test_d3_frozen_version_requires_bump_before_writing_changed_release(self):
        run(self.raw, self.output, self.reports, self.policy)
        manifest_before = (self.output / MANIFEST_NAME).read_bytes()
        data_before = (self.output / 'housing_clean.csv').read_bytes()
        config = json.loads(self.policy.read_text(encoding='utf-8'))
        config['random_seed'] += 1
        write_json(self.policy, config)
        with self.assertRaisesRegex(ValueError, 'increase dataset_version'):
            run(self.raw, self.output, self.reports, self.policy)
        self.assertEqual((self.output / MANIFEST_NAME).read_bytes(), manifest_before)
        self.assertEqual((self.output / 'housing_clean.csv').read_bytes(), data_before)
        config['dataset_version'] = 'test-release-v2'
        write_json(self.policy, config)
        run(self.raw, self.output, self.reports, self.policy)
        document = json.loads((self.output / MANIFEST_NAME).read_text(encoding='utf-8'))
        self.assertEqual(document['dataset_version'], 'test-release-v2')


if __name__ == '__main__':
    unittest.main()

