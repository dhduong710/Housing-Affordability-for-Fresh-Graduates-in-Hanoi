"""D2 regression checks for identity, nullable evidence and split-group stability."""

import copy
import unittest

from src.preprocessing import clean_housing
from src.preprocessing.common import encoded
from src.preprocessing.validate_data import check_housing_split_groups
from tests.test_cleaning import housing, policy


def clean(*raw):
    return clean_housing.clean(list(raw), [], policy(), list(raw[0]))


class HousingDuplicateGroupTests(unittest.TestCase):
    def test_h1_pair_with_missing_bedrooms_is_grouped_without_deleting_raw(self):
        raw = [housing(i, title='Chính chủ bán CHCC tại Trần Quý Kiên', area_text='62 m²',
                       area_m2='62', price_text='5,5 tỷ', price_vnd='5500000000', bedrooms_text='')
               for i in ['46393313', '46393299']]
        before = copy.deepcopy(raw)
        rows, _, report = clean(*raw)
        self.assertEqual(raw, before)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['duplicate_group_id'], rows[1]['duplicate_group_id'])
        self.assertEqual({r['status'] for r in rows}, {'review'})
        self.assertTrue(all('suspected_same_entity' in r['reason_codes'] for r in rows))
        self.assertEqual(report['duplicates']['suspected_entity_groups'], 1)

    def test_missing_room_can_match_one_known_room_count(self):
        rows, _, _ = clean(housing('1', bedrooms_text=''), housing('2', bedrooms_text='2'))
        self.assertEqual(rows[0]['duplicate_group_id'], rows[1]['duplicate_group_id'])
        self.assertEqual({r['status'] for r in rows}, {'review'})

    def test_missing_room_does_not_bridge_two_conflicting_room_counts(self):
        rows, _, report = clean(housing('1', bedrooms_text='2'), housing('2', bedrooms_text=''),
                                housing('3', bedrooms_text='3'))
        self.assertNotEqual(rows[0]['duplicate_group_id'], rows[2]['duplicate_group_id'])
        self.assertTrue(all('duplicate_signature_ambiguous' in r['reason_codes'] for r in rows))
        self.assertEqual({r['status'] for r in rows}, {'review'})
        self.assertEqual(report['duplicates']['ambiguous_signature_blocks'], 1)

    def test_same_room_cohort_can_still_group_inside_an_ambiguous_block(self):
        rows, _, _ = clean(housing('1', bedrooms_text='2'), housing('2', bedrooms_text='2'),
                            housing('3', bedrooms_text='3'), housing('4', bedrooms_text=''))
        self.assertEqual(rows[0]['duplicate_group_id'], rows[1]['duplicate_group_id'])
        self.assertNotEqual(rows[0]['duplicate_group_id'], rows[2]['duplicate_group_id'])
        self.assertEqual({r['status'] for r in rows}, {'review'})

    def test_id_and_signature_links_form_one_connected_group(self):
        rows, _, report = clean(housing('1', title='Bản đầu', source_url='https://batdongsan.com.vn/ban-can-ho-chung-cu-a-pr1'),
                                 housing('1', title='Bản cập nhật', source_url='https://batdongsan.com.vn/ban-can-ho-chung-cu-b-pr1'),
                                 housing('2', title='Bản cập nhật'))
        self.assertEqual(len({r['duplicate_group_id'] for r in rows}), 1)
        self.assertEqual({r['status'] for r in rows}, {'review'})
        self.assertEqual(report['duplicates']['bridged_groups'], 1)

    def test_url_and_signature_links_cannot_overwrite_earlier_identity_groups(self):
        shared = 'https://batdongsan.com.vn/ban-can-ho-chung-cu-a-pr1'
        rows, _, _ = clean(housing('1', title='Bản đầu', source_url=shared),
                            housing('2', title='Bản cập nhật', source_url=shared),
                            housing('3', title='Bản cập nhật'))
        self.assertEqual(len({r['duplicate_group_id'] for r in rows}), 1)
        self.assertEqual({r['status'] for r in rows}, {'review'})

    def test_group_ids_are_independent_of_input_order(self):
        raw = [housing('3', bedrooms_text=''), housing('1'), housing('2', title='Tin khác')]
        first = clean(*raw)[0]
        second = clean(*reversed(raw))[0]
        self.assertEqual({r['listing_id']:r['duplicate_group_id'] for r in first},
                         {r['listing_id']:r['duplicate_group_id'] for r in second})

    def test_equivalent_numeric_area_representations_match(self):
        rows, _, _ = clean(housing('1', area_text='62 m²', area_m2='62', bedrooms_text=''),
                            housing('2', area_text='62,0 m²', area_m2='62.0', bedrooms_text=''))
        self.assertEqual(rows[0]['duplicate_group_id'], rows[1]['duplicate_group_id'])

    def test_area_price_rooms_alone_do_not_group_different_titles_or_locations(self):
        raw = [housing('1'), housing('2', title='Căn hộ khác'),
               housing('3', ward='P. Khác'), housing('4', district='Q. Khác')]
        rows, _, _ = clean(*raw)
        self.assertEqual(len({r['duplicate_group_id'] for r in rows}), 4)
        self.assertTrue(all('suspected_same_entity' not in r['reason_codes'] for r in rows))

    def test_incomplete_required_location_is_not_a_broad_match(self):
        rows, _, report = clean(housing('1', ward=''), housing('2', ward=''))
        self.assertNotEqual(rows[0]['duplicate_group_id'], rows[1]['duplicate_group_id'])
        self.assertEqual(report['duplicates']['incomplete_signature_rows'], 2)

    def test_strong_identity_stays_grouped_even_if_optional_values_conflict(self):
        rows, _, _ = clean(housing('1', bedrooms_text='2'), housing('1', bedrooms_text='3'))
        self.assertEqual(rows[0]['duplicate_group_id'], rows[1]['duplicate_group_id'])
        self.assertEqual({r['status'] for r in rows}, {'review'})

    def test_exact_repeats_only_are_excluded_and_share_the_survivor_group(self):
        rows, _, _ = clean(housing('1'), housing('1'))
        self.assertEqual([r['status'] for r in rows], ['accepted','excluded'])
        self.assertEqual(rows[0]['duplicate_group_id'], rows[1]['duplicate_group_id'])
        rows, _, _ = clean(housing('1'), housing('2'))
        self.assertEqual({r['status'] for r in rows}, {'review'})
        self.assertNotIn('excluded', [r['status'] for r in rows])

    def test_csv_validator_detects_a_signature_split_even_without_a_report_hash(self):
        rows = clean(housing('1', bedrooms_text=''), housing('2'))[0]
        serialized = [{k:encoded(v) for k,v in r.items()} for r in rows]
        self.assertEqual(check_housing_split_groups(serialized), [])
        serialized[1]['duplicate_group_id'] = 'tampered_split'
        self.assertTrue(any('signature split' in e for e in check_housing_split_groups(serialized)))

    def test_csv_validator_detects_a_split_source_identity_or_url(self):
        shared = 'https://batdongsan.com.vn/ban-can-ho-chung-cu-a-pr1'
        rows = clean(housing('1', title='Bản một', source_url=shared),
                     housing('1', title='Bản hai', source_url=shared))[0]
        serialized = [{k:encoded(v) for k,v in r.items()} for r in rows]
        serialized[1]['duplicate_group_id'] = 'tampered_split'
        errors = check_housing_split_groups(serialized)
        self.assertTrue(any('source identity split' in e for e in errors))
        self.assertTrue(any('canonical URL split' in e for e in errors))

    def test_many_identical_prices_and_areas_do_not_form_a_citywide_group(self):
        raw = [housing(str(i), title=f'Căn hộ riêng thứ {i}') for i in range(40)]
        rows, _, report = clean(*raw)
        self.assertEqual(len({r['duplicate_group_id'] for r in rows}), 40)
        self.assertEqual(report['duplicates']['max_split_group_rows'], 1)

    def test_csv_validator_rejects_merging_unrelated_review_groups(self):
        rows = clean(housing('1', title='Căn A'), housing('2', title='Căn A'),
                     housing('3', title='Căn B'), housing('4', title='Căn B'))[0]
        serialized = [{k:encoded(v) for k,v in r.items()} for r in rows]
        self.assertEqual(check_housing_split_groups(serialized), [])
        for row in serialized:
            row['duplicate_group_id'] = 'accidental_citywide_group'
        self.assertTrue(any('unrelated records merged' in e for e in check_housing_split_groups(serialized)))


if __name__ == '__main__':
    unittest.main()
