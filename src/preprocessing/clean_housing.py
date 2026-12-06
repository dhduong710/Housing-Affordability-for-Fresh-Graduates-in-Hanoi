"""Normalize housing and enrich by listing_id with cardinality checks."""

from decimal import Decimal
from .common import (canonical_url, dataset_report, decimal, duplicates, finalize,
                     fold, posted_date, text, utc_timestamp)
from .parsers import (area, housing_title_flags, place_name, price, rooms,
                      title_card_conflicts, title_money_information, title_price_context_resolved)
from .qa_findings import apply_findings

REQUIRED = ['listing_id', 'source_url', 'collected_at_utc', 'title', 'price_text',
            'area_text', 'district', 'ward', 'bedrooms_text', 'bathrooms_text', 'quality_flags']
DETAIL_FIELDS = ['project_name', 'floor_text', 'furniture_text', 'legal_status_text',
                 'house_direction_text', 'balcony_direction_text', 'detail_price_text',
                 'detail_area_text', 'detail_bedrooms_text', 'detail_bathrooms_text', 'detail_text']
ADDED = ['input_row', 'record_id', 'source', 'canonical_url', 'collected_at', 'posted_date',
         'posted_date_precision', 'price_vnd_raw', 'area_m2_raw', 'bedrooms_raw', 'bathrooms_raw',
         'quality_flags_raw', 'district_normalized', 'ward_normalized', 'administrative_reference',
         'property_type', 'property_type_basis', 'detail_available', 'detail_provenance',
         'bedrooms_basis', 'bathrooms_basis', 'duplicate_group_id',
         'status', 'primary_reason', 'reason_codes']


def clean(rows, details, policy, raw_columns, qa_findings=None):
    detail_by_id = {}
    raw_ids = {r['listing_id'] for r in rows}
    for item in details:
        key = item['listing_id']
        if key in detail_by_id or key not in raw_ids:
            raise ValueError('Detail input must have unique IDs and be a subset of housing raw')
        detail_by_id[key] = item
    result = []
    for index, original in enumerate(rows, 2):
        row = dict(original)
        flags, hard, review = set(), set(), set()
        row.update(input_row=index, source=text(original.get('source_site')) or 'batdongsan.com.vn',
                   record_id=f"housing:{original.get('source_site', 'batdongsan.com.vn')}:{original['listing_id']}:{index}")
        for field in ['price_vnd', 'area_m2', 'bedrooms', 'bathrooms', 'quality_flags']:
            row[field + '_raw'] = original.get(field, '')
        row['title'] = text(original['title'])
        row['canonical_url'] = canonical_url(original['source_url'], 'batdongsan.com.vn')
        row['collected_at'] = utc_timestamp(original['collected_at_utc'])
        row['posted_date'], row['posted_date_precision'] = posted_date(original.get('posted_date_text'), original['collected_at_utc'])
        row['district_normalized'] = place_name(original['district'])
        row['ward_normalized'] = place_name(original['ward'])
        row['administrative_reference'] = policy['administrative_reference']
        expected_category = bool(row['canonical_url'] and '/ban-can-ho-chung-cu' in row['canonical_url'])
        row['property_type'] = 'apartment' if expected_category else 'unknown'
        row['property_type_basis'] = 'source_url_category' if expected_category else 'unknown'
        if not original['listing_id'].isdigit():
            hard.add('invalid_listing_id')
        if not row['canonical_url'] or not row['collected_at']:
            hard.add('invalid_provenance')
        if not expected_category:
            review.add('review_property_type')
        if not row['district_normalized'] or not row['title']:
            hard.add('missing_required_text')
        row['price_vnd'] = price(original['price_text'])
        row['area_m2'] = area(original['area_text'])
        row['bedrooms'], row['bathrooms'] = rooms(original['bedrooms_text']), rooms(original['bathrooms_text'])
        row['bedrooms_basis'] = 'listing_card' if row['bedrooms'] is not None else 'missing'
        row['bathrooms_basis'] = 'listing_card' if row['bathrooms'] is not None else 'missing'
        for field in ['price_vnd', 'area_m2']:
            parsed, recorded = row[field], decimal(original.get(field))
            if parsed is not None and recorded is not None and abs(parsed - recorded) > Decimal('0.01'):
                review.add(field + '_raw_parse_mismatch')
        if row['price_vnd'] is None:
            hard.add('negotiable_price' if 'thoa thuan' in fold(original['price_text']) else 'missing_or_ambiguous_price')
        if row['area_m2'] is None:
            hard.add('missing_or_invalid_area')
        # Preserve upstream content warnings. Recompute missingness from normalized fields.
        upstream = set(original['quality_flags'].split(';'))
        review |= upstream & {'review_property_type', 'card_detail_price_mismatch', 'card_detail_area_mismatch'}
        title_flags = housing_title_flags(row['title'])
        for warning in (upstream & {'possible_multi_unit', 'starting_price'}) - title_flags:
            if title_price_context_resolved(row['title'], row['price_vnd'], policy):
                flags.add('upstream_' + warning + '_reclassified')
            else:
                review.add(warning)
        flags |= title_money_information(row['title'])
        review |= title_flags
        review |= title_card_conflicts(row['title'], row['price_vnd'], row['area_m2'], row['bedrooms'], policy)
        detail = detail_by_id.get(original['listing_id'])
        row['detail_available'] = detail is not None
        row['detail_provenance'] = 'supplied_46_row_sample_detail_time_unavailable' if detail else 'not_supplied'
        if detail:
            # Compare card data in both snapshots before enrichment.
            for field in ['price_text', 'area_text']:
                parser = price if field == 'price_text' else area
                left, right = parser(original[field]), parser(detail.get(field, ''))
                if left is not None and right is not None and left != right:
                    review.add('sample_card_' + field + '_changed')
            for field in DETAIL_FIELDS:
                row[field] = text(detail.get(field)) or text(original.get(field)) or None
            for field, parser, tolerance in [('price', price, policy['housing_price_mismatch_tolerance']),
                                             ('area', area, policy['housing_area_mismatch_tolerance'])]:
                card = row['price_vnd' if field == 'price' else 'area_m2']
                enriched = parser(detail.get('detail_' + field + '_text'))
                if card is not None and enriched is not None and abs(card - enriched) / enriched > Decimal(str(tolerance)):
                    review.add('card_detail_' + field + '_mismatch')
            for field in ['bedrooms', 'bathrooms']:
                enriched = rooms(detail.get('detail_' + field + '_text'))
                if row[field] is None and enriched is not None:
                    row[field], row[field + '_basis'] = enriched, 'detail_sample'
                elif enriched is not None and row[field] != enriched:
                    review.add('card_detail_' + field + '_mismatch')
        else:
            for field in DETAIL_FIELDS:
                row[field] = text(original.get(field)) or None
        for field in ['bedrooms', 'bathrooms', 'ward_normalized', 'project_name', 'detail_text']:
            if row[field] is None or row[field] == '':
                flags.add('missing_' + field)
        row['price_per_m2_million'] = (row['price_vnd'] / row['area_m2'] / 10**6).quantize(Decimal('0.01')) if row['price_vnd'] and row['area_m2'] else None
        if row['price_per_m2_million'] is not None and not Decimal(str(policy['housing_unit_price_review_min_million'])) <= row['price_per_m2_million'] <= Decimal(str(policy['housing_unit_price_review_max_million'])):
            review.add('review_price_per_m2')
        if row['area_m2'] and row['area_m2'] > Decimal(str(policy['housing_area_review_max_m2'])):
            review.add('review_large_area')
        if row['posted_date'] is None:
            flags.add('posted_date_unresolved')
        apply_findings((qa_findings or {}).get(original['listing_id'], []), flags, review)
        row.update(flags=flags, hard=hard, review=review)
        result.append(row)
    duplicate_summary = duplicates(result, 'listing_id',
                                   ['title', 'district_normalized', 'ward_normalized', 'area_m2', 'bedrooms'],
                                   'housing_', optional_signature_fields={'bedrooms'})
    result = finalize(result)
    columns = list(dict.fromkeys(raw_columns + ['price_vnd', 'area_m2', 'bedrooms', 'bathrooms', 'price_per_m2_million'] + DETAIL_FIELDS + ADDED))
    for row in result:
        for key in columns:
            row.setdefault(key, None)
    report = dataset_report(rows, result, raw_columns, columns, 'district_normalized', duplicate_summary)
    report['detail_integration'] = {'input_rows': len(rows), 'detail_rows': len(details), 'output_rows': len(result),
                                  'joined_ids': len(detail_by_id), 'cardinality': 'many raw rows to unique detail ID; one-to-one on supplied snapshot'}
    return result, columns, report

