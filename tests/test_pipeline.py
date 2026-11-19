import shutil
import uuid
import unittest
from pathlib import Path

from src.preprocessing.common import ROOT, read_csv, sha256, write_csv, write_json
from src.preprocessing.run_pipeline import run
from src.preprocessing.validate_data import validate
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
        self.policy = ROOT / 'config/quality_policy.json'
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


if __name__ == '__main__':
    unittest.main()

