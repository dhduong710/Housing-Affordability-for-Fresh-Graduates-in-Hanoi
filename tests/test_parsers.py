import unittest
from decimal import Decimal

from src.preprocessing.common import canonical_url, posted_date, utc_timestamp
from src.preprocessing.parsers import (area, housing_title_flags, occupation, price,
                                       rooms, salary_metadata, title_card_conflicts)
from src.preprocessing.source_job_parsers import number, parse_experience, parse_location, parse_salary


class ParsingTests(unittest.TestCase):
    def test_d1_starting_prices_include_short_units_and_masked_digits(self):
        for title in ['Giá chỉ từ 58tr/m2', 'Giá từ 7xtr/m²',
                      'Giá chỉ từ 6,x tỷ', 'Giá từ 6.x tỷ', 'Giá từ 6 tỷ']:
            with self.subTest(title=title):
                self.assertIn('starting_price', housing_title_flags(title))
        self.assertIn('ambiguous_title_price', housing_title_flags('Bán căn hộ giá 6,x tỷ'))

    def test_d1_additive_unit_discount_and_rent_are_not_multiple_apartments(self):
        for title in ['Bán căn hộ giá 7 tỷ 650 tr',
                      'Bán căn hộ giá 6 tỷ, đơn giá 100 triệu/m2',
                      'Bán căn hộ giá 6 tỷ, giảm 500 triệu',
                      'Bán căn hộ giá 6 tỷ, chiết khấu 500 triệu',
                      'Bán căn hộ giá 6 tỷ, cho thuê 15 triệu/tháng',
                      'Bán căn hộ giá 6 tỷ, trả trước 2 tỷ']:
            with self.subTest(title=title):
                self.assertNotIn('possible_multi_unit', housing_title_flags(title))

    def test_d1_real_multiple_offers_and_aggregation_remain_reviewable(self):
        for title in ['Bán 2 căn hộ giá 5 tỷ và 6 tỷ',
                      'Bán căn 55m2 giá 3 tỷ, căn 70m2 giá 4 tỷ',
                      'Tổng hợp các căn hộ chuyển nhượng tại The Emerald',
                      'Quỹ căn hộ giá tốt 5 tỷ', 'Bán căn hộ 5 tỷ hoặc 6 tỷ']:
            with self.subTest(title=title):
                self.assertIn('possible_multi_unit', housing_title_flags(title))

    def test_d1_auxiliary_amounts_without_identifiable_sale_total_are_held(self):
        for title in ['Chỉ cần trả trước 4,2 tỷ để sở hữu căn hộ',
                      'Vốn ban đầu từ 1 tỷ sở hữu căn hộ',
                      'Cho thuê căn hộ 15 triệu/tháng', 'Giảm 1 tỷ cho căn hộ']:
            with self.subTest(title=title):
                self.assertIn('sale_price_unconfirmed', housing_title_flags(title))
        self.assertNotIn('starting_price', housing_title_flags('Giá bán 6 tỷ, vốn ban đầu từ 1 tỷ'))

    def test_d1_exact_sale_price_is_checked_even_with_auxiliary_amounts(self):
        policy = {'housing_price_mismatch_tolerance': .01, 'housing_area_mismatch_tolerance': .02}
        for title in ['Giá bán 7 tỷ 650 tr', 'Giá bán 6 tỷ, giảm 500 triệu',
                      'Giá bán 6 tỷ, cho thuê 15 triệu/tháng', 'Giá bán 6 tỷ, trả trước 2 tỷ']:
            with self.subTest(title=title):
                flags = title_card_conflicts(title, Decimal(5_000_000_000), Decimal(100), 2, policy)
                self.assertIn('title_card_price_mismatch', flags)

    def test_d1_equivalent_comma_prices_are_not_ambiguous(self):
        policy = {'housing_price_mismatch_tolerance': .01, 'housing_area_mismatch_tolerance': .02}
        for title, card in [('Giá 5,650 tỷ', 5_650_000_000),
                            ('Tổng giá 4,192 tỷ', 4_190_000_000),
                            ('Giá 5.650 tỷ', 5_650_000_000)]:
            with self.subTest(title=title):
                flags = title_card_conflicts(title, Decimal(card), Decimal(100), 2, policy)
                self.assertNotIn('title_price_separator_ambiguous', flags)
                self.assertNotIn('title_card_price_mismatch', flags)
        self.assertIn('title_price_separator_ambiguous', title_card_conflicts(
            'Giá 5.650 tỷ', Decimal(4_000_000_000), Decimal(100), 2, policy))

    def test_d1_flex_room_does_not_consume_the_following_price(self):
        policy = {'housing_price_mismatch_tolerance': .01, 'housing_area_mismatch_tolerance': .02}
        for title in ['Căn 1PN + 2,5 tỷ', 'Căn 1PN + 2.5 tỷ', 'Căn 1PN + 2 tỷ']:
            with self.subTest(title=title):
                flags = title_card_conflicts(title, Decimal(2_500_000_000), Decimal(50), 1, policy)
                self.assertNotIn('flex_room_count_requires_review', flags)
        self.assertIn('flex_room_count_requires_review', title_card_conflicts(
            'Căn 2PN + 1 full đồ', Decimal(5_000_000_000), Decimal(100), 3, policy))
        for title in ['Căn 2PN+1, giá 5 tỷ', 'Căn 2PN+1, 2WC giá 5 tỷ']:
            self.assertIn('flex_room_count_requires_review', title_card_conflicts(
                title, Decimal(5_000_000_000), Decimal(100), 3, policy))

    def test_d1_context_labels_do_not_cross_names_or_new_asking_prices(self):
        policy = {'housing_price_mismatch_tolerance': .01, 'housing_area_mismatch_tolerance': .02}
        for title in ['Căn Hoàng Minh Giám, 4,9 tỷ', 'Giá giảm còn 4,9 tỷ',
                      'Giảm cực sốc, chỉ 4,9 tỷ', 'Không giảm giá, đúng 4,9 tỷ']:
            with self.subTest(title=title):
                self.assertNotIn('sale_price_unconfirmed', housing_title_flags(title))
                self.assertNotIn('title_card_price_mismatch', title_card_conflicts(
                    title, Decimal(4_900_000_000), Decimal(100), 2, policy))

    def test_d1_compact_additive_prices_are_checked_as_a_whole(self):
        policy = {'housing_price_mismatch_tolerance': .01, 'housing_area_mismatch_tolerance': .02}
        self.assertNotIn('possible_multi_unit', housing_title_flags('Giá 2ty681tr'))
        self.assertNotIn('title_card_price_mismatch', title_card_conflicts(
            'Giá 2ty681tr', Decimal(2_680_000_000), Decimal(100), 2, policy))
        self.assertIn('title_card_price_mismatch', title_card_conflicts(
            'Giá 2ty681tr', Decimal(2_000_000_000), Decimal(100), 2, policy))
        self.assertIn('possible_multi_unit', housing_title_flags('Giá 3ty050 tỷ'))

    def test_vietnamese_numbers_and_malformed_values(self):
        for source, expected in [('1.234,5', '1234.5'), ('1,234.5', '1234.5'), ('1.234.567', '1234567'), ('5,25', '5.25')]:
            with self.subTest(source=source):
                self.assertEqual(number(source), Decimal(expected))
        for source in ['1..2', '-1', 'NaN', 'Infinity']:
            with self.subTest(source=source), self.assertRaises(ValueError):
                number(source)

    def test_housing_price_does_not_sum_a_range(self):
        self.assertEqual(price('5 tỷ 500 triệu'), 5_500_000_000)
        self.assertEqual(price('5,5 tỷ'), 5_500_000_000)
        self.assertEqual(price('5,399 tỷ'), 5_399_000_000)
        for source in ['5 - 6 tỷ', 'Giá thỏa thuận', 'Từ 5 tỷ', '100 triệu/m²', '0 tỷ']:
            with self.subTest(source=source):
                self.assertIsNone(price(source))

    def test_area_and_rooms_are_single_positive_values(self):
        self.assertEqual(area('72,5 m²'), Decimal('72.5'))
        self.assertEqual(area('1.200 m2'), Decimal(1200))
        self.assertIsNone(area('70 - 80 m²'))
        self.assertIsNone(area('0 m2'))
        self.assertEqual(rooms('2 PN'), 2)
        self.assertIsNone(rooms('2-3 PN'))

    def test_experience_assignment_and_open_boundaries(self):
        expected = {'Không yêu cầu': True, 'Dưới 1 năm': True, '1 năm': True,
                    '12 tháng': True, 'Trên 1 năm': False, '13 tháng': False,
                    '2 năm': False, '1–3 năm': True, '18–36 tháng': False,
                    'Có kinh nghiệm': None, 'Fresher': None, 'Dưới 0 tháng': None,
                    '3–1 năm': None}
        for source, eligible in expected.items():
            with self.subTest(source=source):
                self.assertIs(parse_experience(source)['is_entry_level'], eligible)
        self.assertIs(parse_experience('Trên 1 năm')['experience_min_inclusive'], False)
        self.assertIs(parse_experience('Dưới 1 năm')['experience_max_inclusive'], False)

    def test_location_three_valued_logic(self):
        for source, expected in [('Hà Nội', True), ('HN & Hồ Chí Minh', True),
                                 ('Bắc Ninh', False), ('Toàn quốc', None),
                                 ('Bắc Ninh & 2 nơi khác', None), ('', None)]:
            with self.subTest(source=source):
                self.assertIs(parse_location(source)['is_hanoi'], expected)
        self.assertIs(parse_location('Hà Nội & Hồ Chí Minh')['is_multi_location'], True)

    def test_salary_closed_open_foreign_and_negotiable(self):
        self.assertEqual(parse_salary('12–15 triệu', 'topcv')['salary_min'], 12_000_000)
        self.assertEqual(parse_salary('12–15 triệu', 'topcv')['salary_max'], 15_000_000)
        self.assertIsNone(parse_salary('Từ 10 triệu', 'topcv')['salary_max'])
        self.assertIsNone(parse_salary('Tới 20 triệu', 'topcv')['salary_min'])
        self.assertEqual(parse_salary('1,000 - 1,500 USD')['salary_currency'], 'USD')
        for source in ['Thoả thuận', '15 - 10 triệu', '0 triệu', '10 triệu + hoa hồng']:
            self.assertIsNone(parse_salary(source, 'topcv')['salary_min'])
        self.assertEqual(salary_metadata('10 triệu')['salary_period_basis'], 'assumed_month')
        self.assertEqual(salary_metadata('10 triệu/tháng')['salary_period_basis'], 'explicit')
        self.assertEqual(salary_metadata('Thu nhập 10 triệu')['salary_type'], 'total')

    def test_dates_use_collection_vietnam_day_not_execution_day(self):
        self.assertEqual(posted_date('Đăng hôm qua', '2026-11-04T20:00:00+00:00'), ('2026-11-04', 'relative_day'))
        self.assertEqual(posted_date('Đăng 1 tuần trước', '2026-11-04T20:00:00+00:00'), (None, 'relative_coarse'))
        self.assertIsNone(utc_timestamp('2026-11-04T20:00:00'))
        self.assertEqual(utc_timestamp('2026-11-05T03:00:00+07:00'), '2026-11-04T20:00:00+00:00')

    def test_urls_and_occupation_uncertainty(self):
        self.assertEqual(canonical_url('https://www.topcv.vn/viec-lam/a/123.html?tracking=x', 'topcv.vn'), 'https://topcv.vn/viec-lam/a/123.html')
        self.assertIsNone(canonical_url('https://topcv.vn.evil.example/a', 'topcv.vn'))
        self.assertIsNone(canonical_url('https://user@topcv.vn/a', 'topcv.vn'))
        self.assertEqual(occupation('Lập trình viên Python'), ('software_data', 'title_keyword'))
        self.assertEqual(occupation('Nhân viên'), ('unknown', 'unresolved'))


if __name__ == '__main__':
    unittest.main()

