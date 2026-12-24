import copy
import json
import unittest
from decimal import Decimal

from src.preprocessing import clean_housing, clean_salary
from src.preprocessing.common import ROOT


def policy():
    return json.loads((ROOT / 'config/quality_policy.json').read_text(encoding='utf-8'))


def housing(identifier='1', **changes):
    row = dict(listing_id=identifier, source_site='batdongsan.com.vn',
               source_url=f'https://batdongsan.com.vn/ban-can-ho-chung-cu-a-pr{identifier}',
               collected_at_utc='2026-11-04T10:00:00+00:00', title='Bán căn hộ thử nghiệm',
               price_text='5 tỷ', area_text='100 m²', district='Q. Cầu Giấy', ward='P. Dịch Vọng',
               bedrooms_text='2', bathrooms_text='', price_vnd='5000000000', area_m2='100',
               quality_flags='', posted_date_text='Đăng hôm nay')
    row.update(changes)
    return row


def job(identifier='1', **changes):
    row = dict(job_id=identifier, source='topcv',
               source_url=f'https://www.topcv.vn/viec-lam/nhan-vien/{identifier}.html',
               collected_at='2026-11-04T10:00:00+00:00', job_title='Nhân viên kế toán',
               company='Công ty mẫu', location='Hà Nội', experience='Không yêu cầu',
               salary_text='12 - 15 triệu', posted_text='Đăng hôm nay')
    row.update(changes)
    return row


class HousingCleaningTests(unittest.TestCase):
    def test_d1_upstream_multi_unit_warning_requires_corroborated_total_to_clear(self):
        raw = [housing(title='Bán căn giá 5 tỷ, giảm 500 triệu', quality_flags='possible_multi_unit')]
        row = clean_housing.clean(raw, [], policy(), list(raw[0]))[0][0]
        self.assertEqual(row['status'], 'accepted')
        self.assertIn('upstream_possible_multi_unit_reclassified', row['quality_flags'])
        self.assertEqual(row['quality_flags_raw'], 'possible_multi_unit')
        for title in ['Giảm 500 triệu cho căn hộ', 'Quỹ căn giá 5 tỷ, giảm 500 triệu',
                      'Bán căn giá 6 tỷ, giảm 500 triệu']:
            raw[0]['title'] = title
            row = clean_housing.clean(raw, [], policy(), list(raw[0]))[0][0]
            self.assertEqual(row['status'], 'review')
            self.assertIn('possible_multi_unit', row['reason_codes'])

    def test_d1_starting_ambiguous_and_prepayment_offers_are_not_accepted(self):
        for title in ['Giá chỉ từ 58tr/m2', 'Giá từ 7xtr/m2', 'Giá chỉ từ 6,x tỷ',
                      'Giá 6,x tỷ', 'Chỉ cần trả trước 1 tỷ có căn hộ']:
            with self.subTest(title=title):
                raw = [housing(title=title)]
                row = clean_housing.clean(raw, [], policy(), list(raw[0]))[0][0]
                self.assertEqual(row['status'], 'review')
                self.assertEqual(row['price_vnd'], 5_000_000_000)

    def test_d1_auxiliary_unit_price_is_still_checked_for_consistency(self):
        raw = [housing(title='Giá 5 tỷ, đơn giá 80 triệu/m2', quality_flags='possible_multi_unit')]
        row = clean_housing.clean(raw, [], policy(), list(raw[0]))[0][0]
        self.assertEqual(row['status'], 'review')
        self.assertIn('title_card_unit_price_mismatch', row['reason_codes'])

    def test_d1_provisional_qa_can_hold_but_never_replace_snapshot_values(self):
        raw = [housing()]
        frozen = copy.deepcopy(raw)
        findings = {'1': [{'action': 'hold', 'reason': 'qa_sale_price_unconfirmed'},
                          {'action': 'annotate', 'reason': 'qa_temporal_update_observed'}]}
        row = clean_housing.clean(raw, [], policy(), list(raw[0]), findings)[0][0]
        self.assertEqual(row['status'], 'review')
        self.assertIn('qa_sale_price_unconfirmed', row['reason_codes'])
        self.assertIn('qa_temporal_update_observed', row['quality_flags'])
        self.assertEqual(row['price_vnd'], 5_000_000_000)
        self.assertEqual(row['area_m2'], 100)
        self.assertEqual(raw, frozen)

    def test_detail_join_is_one_to_one_and_only_fills_missing_rooms(self):
        raw = [housing(bedrooms_text='')]
        frozen = copy.deepcopy(raw)
        detail = dict(raw[0], detail_bedrooms_text='3', detail_bathrooms_text='2',
                      project_name='Dự án mẫu', detail_price_text='5 tỷ', detail_area_text='100 m²')
        rows, _, report = clean_housing.clean(raw, [detail], policy(), list(raw[0]))
        self.assertEqual(raw, frozen)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['bedrooms'], 3)
        self.assertEqual(rows[0]['bedrooms_basis'], 'detail_sample')
        self.assertEqual(rows[0]['project_name'], 'Dự án mẫu')
        self.assertEqual(report['detail_integration']['joined_ids'], 1)

    def test_detail_orphan_and_duplicate_id_are_rejected(self):
        raw = [housing()]
        for detail in [[housing('2')], [housing(), housing()]]:
            with self.assertRaises(ValueError):
                clean_housing.clean(raw, detail, policy(), list(raw[0]))

    def test_missing_price_excluded_but_extreme_value_held_for_review(self):
        raw = [housing('1', price_text='Giá thỏa thuận'),
               housing('2', title='Căn penthouse', area_text='600 m²', area_m2='600')]
        rows, _, _ = clean_housing.clean(raw, [], policy(), list(raw[0]))
        self.assertEqual(rows[0]['status'], 'excluded')
        self.assertIn('negotiable_price', rows[0]['reason_codes'])
        self.assertEqual(rows[1]['status'], 'review')
        self.assertIn('review_large_area', rows[1]['reason_codes'])

    def test_card_detail_conflict_does_not_silently_replace_card(self):
        raw = [housing()]
        detail = dict(raw[0], detail_price_text='6 tỷ', detail_area_text='120 m²')
        rows, _, _ = clean_housing.clean(raw, [detail], policy(), list(raw[0]))
        self.assertEqual(rows[0]['price_vnd'], 5_000_000_000)
        self.assertEqual(rows[0]['status'], 'review')
        self.assertIn('card_detail_price_mismatch', rows[0]['reason_codes'])

    def test_different_ids_equal_signature_are_not_deleted_as_confirmed_duplicates(self):
        raw = [housing('1'), housing('2')]
        rows, _, report = clean_housing.clean(raw, [], policy(), list(raw[0]))
        self.assertEqual(len(rows), 2)
        self.assertEqual({r['status'] for r in rows}, {'review'})
        self.assertEqual(rows[0]['duplicate_group_id'], rows[1]['duplicate_group_id'])
        self.assertEqual(report['duplicates']['suspected_entity_groups'], 1)

    def test_exact_repeat_retains_one_canonical_but_conflicting_id_requires_review(self):
        raw = [housing(), housing()]
        rows, _, _ = clean_housing.clean(raw, [], policy(), list(raw[0]))
        self.assertEqual([r['status'] for r in rows], ['accepted', 'excluded'])
        self.assertIn('exact_duplicate_record', rows[1]['reason_codes'])
        raw[1]['price_text'] = '6 tỷ'
        rows, _, _ = clean_housing.clean(raw, [], policy(), list(raw[0]))
        self.assertEqual({r['status'] for r in rows}, {'review'})

    def test_title_card_area_mismatch_found_in_snapshot_is_held(self):
        raw = [housing(title='Bán căn 3 ngủ 90m chung cư', area_text='83 m²', area_m2='83')]
        row = clean_housing.clean(raw, [], policy(), list(raw[0]))[0][0]
        self.assertIn('title_card_area_mismatch', row['reason_codes'])

    def test_approximate_price_is_not_treated_as_exact_but_flex_room_needs_review(self):
        raw = [housing(title='Bán căn nhỉnh 5 tỷ 2PN+1', price_text='5,55 tỷ', price_vnd='5550000000')]
        row = clean_housing.clean(raw, [], policy(), list(raw[0]))[0][0]
        self.assertNotIn('title_card_price_mismatch', row['reason_codes'])
        self.assertIn('flex_room_count_requires_review', row['reason_codes'])


class SalaryCleaningTests(unittest.TestCase):
    def test_d1_salary_source_finding_is_a_warning_not_a_third_filter(self):
        raw = [job(experience='3 năm')]
        findings = {'1': [{'action': 'hold', 'reason': 'qa_salary_component_unconfirmed'}]}
        row = clean_salary.clean(raw, policy(), list(raw[0]), findings)[0][0]
        self.assertEqual(row['status'], 'accepted')
        self.assertTrue(row['needs_review'])
        self.assertIn('qa_salary_component_unconfirmed', row['review_flags'])
        self.assertEqual(row['salary_tax_basis'], 'unknown')
        self.assertTrue(all(row[k] == raw[0][k] for k in raw[0]))

    def run_rows(self, *rows, config=None):
        return clean_salary.clean(list(rows), config or policy(), list(rows[0]))[0]

    def test_two_years_retained_and_raw_values_are_preserved(self):
        raw = job(experience='2 năm')
        row = self.run_rows(raw)[0]
        self.assertIs(row['is_entry_level'], False)
        self.assertEqual(row['status'], 'accepted')
        self.assertIs(row['is_initial_year_reference'], False)
        self.assertTrue(all(row[k] == v for k, v in raw.items()))

    def test_uncertain_location_is_retained_with_warning(self):
        row = self.run_rows(job(location='Toàn quốc'))[0]
        self.assertIsNone(row['is_hanoi'])
        self.assertIs(row['is_eligible'], True)
        self.assertEqual(row['status'], 'accepted')
        self.assertIn('unknown_location', row['review_flags'])

    def test_midpoint_is_only_defined_for_closed_intervals(self):
        row = self.run_rows(job())[0]
        self.assertEqual(row['salary_avg_vnd_month'], 13_500_000)
        open_row = self.run_rows(job(salary_text='Từ 10 triệu'))[0]
        self.assertIsNone(open_row['salary_avg_vnd_month'])
        self.assertEqual(open_row['salary_bound_type'], 'lower_only')

    def test_annual_vnd_is_divided_by_12_foreign_and_hourly_are_retained(self):
        annual = self.run_rows(job(salary_text='120 - 240 triệu/năm'))[0]
        self.assertEqual(annual['salary_min_vnd_month'], 10_000_000)
        self.assertEqual(annual['salary_max_vnd_month'], 20_000_000)
        for source in ['1000 - 1500 USD/tháng', '50 nghìn/giờ']:
            row = self.run_rows(job(salary_text=source))[0]
            self.assertEqual(row['status'], 'accepted')
            self.assertTrue(row['needs_review'])
            self.assertIsNone(row['salary_avg_vnd_month'])

    def test_assumed_month_is_visible_and_can_be_disabled(self):
        row = self.run_rows(job())[0]
        self.assertEqual(row['salary_period_basis'], 'assumed_month')
        config = policy()
        config['assume_salary_month_if_unspecified'] = False
        self.assertEqual(self.run_rows(job(), config=config)[0]['status'], 'accepted')
        self.assertIsNone(self.run_rows(job(), config=config)[0]['salary_avg_vnd_month'])

    def test_seniority_and_multi_location_only_create_warnings(self):
        row = self.run_rows(job(job_title='Senior kế toán'))[0]
        self.assertIs(row['is_entry_level'], True)
        self.assertEqual(row['status'], 'accepted')
        self.assertIn('seniority_title_conflicts_with_experience', row['review_flags'])
        row = self.run_rows(job(location='Hà Nội & Hồ Chí Minh'))[0]
        self.assertEqual(row['status'], 'accepted')
        self.assertIs(row['is_multi_location'], True)
        row = self.run_rows(job(job_title='Kế Toán Trưởng', experience='1 năm'))[0]
        self.assertEqual(row['status'], 'accepted')
        self.assertTrue(row['needs_review'])

    def test_only_known_outside_hanoi_and_absent_salary_labels_exclude(self):
        for source in ['', 'Thoả thuận', 'Không lương']:
            row = self.run_rows(job(salary_text=source))[0]
            self.assertEqual(row['reason_codes'], 'missing_salary_label')
        row = self.run_rows(job(location='Đà Nẵng', salary_text='Thoả thuận'))[0]
        self.assertEqual(row['status'], 'excluded')
        self.assertEqual(row['primary_reason'], 'outside_hanoi')
        self.assertEqual(set(row['reason_codes'].split(';')), {'outside_hanoi', 'missing_salary_label'})

    def test_zero_and_unparsed_numeric_salary_labels_are_preserved(self):
        for source in ['0.0 - 0.0 triệu', '0.0 - 0.1 triệu', '10 triệu + hoa hồng']:
            row = self.run_rows(job(salary_text=source))[0]
            self.assertEqual(row['status'], 'accepted')
            self.assertTrue(row['has_salary_label'])
            self.assertTrue(row['needs_review'])
        row = self.run_rows(job(salary_text='0.0 - 0.1 triệu'))[0]
        self.assertEqual(row['salary_min'], 0)
        self.assertEqual(row['salary_max'], 100_000)

    def test_duplicates_and_bad_provenance_never_add_exclusion_rules(self):
        rows = self.run_rows(job(), job())
        self.assertEqual([r['status'] for r in rows], ['accepted', 'accepted'])
        row = self.run_rows(job(job_id='', company='', source_url='bad', collected_at='bad', experience='Chưa rõ'))[0]
        self.assertEqual(row['status'], 'accepted')
        self.assertTrue(row['needs_review'])


if __name__ == '__main__':
    unittest.main()

