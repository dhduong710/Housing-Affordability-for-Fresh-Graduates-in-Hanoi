import unittest
from decimal import Decimal

from src.preprocessing.common import canonical_url, posted_date, utc_timestamp
from src.preprocessing.parsers import area, occupation, price, rooms, salary_metadata
from src.preprocessing.source_job_parsers import number, parse_experience, parse_location, parse_salary


class ParsingTests(unittest.TestCase):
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

