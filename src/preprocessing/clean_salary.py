"""Keep every salary-labelled job unless its location is explicitly outside Hanoi.

Experience, currency, period and QA diagnostics are annotations, never filters.
"""

import re
from collections import Counter
from decimal import Decimal

from .common import (canonical_url, coverage, dataset_report, duplicates, finalize, fold,
                     posted_date, text, utc_timestamp)
from .parsers import has_salary_label, occupation, parse_experience, parse_location, parse_salary, salary_metadata
from .qa_findings import apply_findings

REQUIRED = ['job_id', 'source', 'source_url', 'collected_at', 'job_title', 'company',
            'location', 'experience', 'salary_text', 'posted_text']
ADDED = ['input_row', 'record_id', 'canonical_url', 'collected_at_utc', 'posted_date',
         'posted_date_precision', 'location_normalized', 'is_hanoi', 'is_multi_location',
         'experience_min_months', 'experience_max_months', 'experience_min_inclusive',
         'experience_max_inclusive', 'is_entry_level', 'is_initial_year_reference',
         'has_salary_label', 'is_eligible', 'needs_review', 'review_flags',
         'salary_min', 'salary_max', 'salary_currency', 'salary_period', 'salary_period_basis',
         'salary_type', 'salary_tax_basis', 'salary_bound_type', 'salary_min_inclusive', 'salary_max_inclusive',
         'salary_min_vnd_month', 'salary_max_vnd_month', 'salary_avg_vnd_month', 'salary_conversion_basis',
         'occupation_group', 'occupation_basis', 'industry', 'duplicate_group_id',
         'quality_flags', 'status', 'primary_reason', 'reason_codes']


def clean(rows, policy, raw_columns, qa_findings=None):
    result = []
    for index, original in enumerate(rows, 2):
        row = dict(original)  # Preserve all ten raw job columns byte-for-value in processed CSV.
        flags, hard, review = set(), set(), set()
        row.update(input_row=index, record_id=f"jobs:{original['source']}:{original['job_id']}:{index}",
                   canonical_url=canonical_url(original['source_url'], 'topcv.vn'),
                   collected_at_utc=utc_timestamp(original['collected_at']))
        row['posted_date'], row['posted_date_precision'] = posted_date(original['posted_text'], original['collected_at'])
        row.update(parse_location(original['location']))
        row.update(parse_experience(original['experience'], policy['experience_limit_months']))
        row.update(parse_salary(original['salary_text'], original['source'], allow_zero=True))
        row.update(salary_metadata(original['salary_text']))
        if row['salary_period_basis'] == 'assumed_month':
            flags.add('salary_period_assumed_month')
            if not policy['assume_salary_month_if_unspecified']:
                row['salary_period'] = None
        hanoi, entry = row['is_hanoi'], row['is_entry_level']
        row['is_initial_year_reference'] = entry
        row['has_salary_label'] = has_salary_label(original['salary_text'])
        row['is_eligible'] = hanoi is not False and row['has_salary_label']
        if not original['job_id'].isdigit() or not row['canonical_url'] or not row['collected_at_utc']:
            review.add('invalid_provenance')
        if not text(original['job_title']) or not text(original['company']):
            review.add('missing_required_text')
        if hanoi is False:
            hard.add('outside_hanoi')
        elif hanoi is None:
            review.add('unknown_location')
        if entry is None:
            review.add('unknown_experience')
        if not row['has_salary_label']:
            hard.add('missing_salary_label')
        if row['is_multi_location']:
            flags.add('multi_location_includes_or_may_include_hanoi')
            if not policy['accept_multi_location_hanoi']:
                review.add('multi_location_requires_review')
        # Title evidence is a warning, never a replacement for the experience requirement.
        if entry is True and re.search(r'\bsenior\b|\btruong (?:phong|nhom)\b|\bgiam doc\b|ke toan truong|\bchief\b|head of|team lead|\bmanager\b|\bcao cap\b', fold(original['job_title'])):
            review.add('seniority_title_conflicts_with_experience')
        row['occupation_group'], row['occupation_basis'] = occupation(original['job_title'])
        row['industry'] = 'unknown'  # Employer industry was not collected.
        if row['occupation_group'] == 'unknown':
            flags.add('occupation_unresolved')
        if row['salary_type'] == 'unknown':
            flags.add('salary_type_unknown')
        if row['salary_tax_basis'] == 'unknown':
            flags.add('salary_tax_basis_unknown')
        low, high = row['salary_min'], row['salary_max']
        row['salary_bound_type'] = 'closed' if low is not None and high is not None else 'lower_only' if low is not None else 'upper_only' if high is not None else 'missing'
        salary_folded = fold(original['salary_text'])
        row['salary_min_inclusive'] = None if low is None else not bool(re.match(r'^(?:tren|hon)\s', salary_folded))
        row['salary_max_inclusive'] = None if high is None else not bool(re.match(r'^duoi\s', salary_folded))
        row['salary_min_vnd_month'] = row['salary_max_vnd_month'] = row['salary_avg_vnd_month'] = None
        row['salary_conversion_basis'] = 'unavailable'
        if low is None and high is None:
            flags.add('negotiable_salary' if row['salary_type'] == 'negotiable' else 'missing_or_unparsed_salary')
            if row['has_salary_label']:
                review.add('salary_label_not_parsed')
        if any(v == 0 for v in [low, high] if v is not None):
            review.add('zero_salary_bound')
        if row['salary_currency'] != 'VND':
            flags.add('currency_not_normalized_to_vnd')
            if low is not None or high is not None:
                review.add('currency_conversion_not_supplied')
        if row['salary_period'] not in {'month', 'year'}:
            flags.add('period_not_normalized_to_month')
            if low is not None or high is not None:
                review.add('unsupported_or_unknown_salary_period')
        if row['salary_currency'] == 'VND' and row['salary_period'] in {'month', 'year'}:
            divisor = Decimal(12) if row['salary_period'] == 'year' else Decimal(1)
            row['salary_min_vnd_month'] = low / divisor if low is not None else None
            row['salary_max_vnd_month'] = high / divisor if high is not None else None
            row['salary_conversion_basis'] = 'annual_divided_by_12' if divisor == 12 else 'vnd_month_' + row['salary_period_basis']
            if low is not None and high is not None:
                row['salary_avg_vnd_month'] = (low + high) / divisor / 2
        if low is None or high is None:
            flags.add('salary_interval_open_or_missing')
        if row['posted_date'] is None:
            flags.add('posted_date_unresolved')
        apply_findings((qa_findings or {}).get(original['job_id'], []), flags, review)
        row.update(flags=flags, hard=hard, review=review)
        result.append(row)
    duplicate_summary = duplicates(result, 'job_id', ['job_title', 'company', 'location_normalized', 'experience', 'salary_text'], 'jobs_')
    for row in result:
        # The user's two exclusion criteria are authoritative. Even exact
        # duplicates/provenance issues remain as diagnostics, not row deletion.
        warning_reasons = row['review'] | (row['hard'] - {'outside_hanoi', 'missing_salary_label'})
        row['hard'] &= {'outside_hanoi', 'missing_salary_label'}
        row['flags'] |= warning_reasons
        row['review_flags'] = ';'.join(sorted(warning_reasons))
        row['needs_review'] = bool(warning_reasons)
        row['review'] = set()
    result = finalize(result)
    for row in result:
        # Disjoint funnel: known outside first, then absent salary label.
        if row['is_hanoi'] is False:
            row['primary_reason'] = 'outside_hanoi'
    columns = list(dict.fromkeys(raw_columns + ADDED))
    report = dataset_report(rows, result, raw_columns, columns, 'source', duplicate_summary)
    report['coverage_by_location'] = coverage([
        dict(r, location_scope='confirmed_hanoi' if r['is_hanoi'] is True else
             'known_outside_hanoi' if r['is_hanoi'] is False else 'unknown_location') for r in result], 'location_scope')
    report['eligibility'] = {name: {str(value).lower() if value is not None else 'unknown': sum(r[name] is value for r in result)
                                   for value in (True, False, None)} for name in ['is_hanoi', 'is_entry_level', 'has_salary_label', 'is_eligible']}
    report['selection_funnel'] = {
        'raw': len(result),
        'excluded_known_outside_hanoi': sum(r['is_hanoi'] is False for r in result),
        'excluded_missing_salary_label_after_location': sum(r['is_hanoi'] is not False and not r['has_salary_label'] for r in result),
        'retained': sum(r['is_eligible'] for r in result),
    }
    report['retained_location'] = dict(Counter('confirmed_hanoi' if r['is_hanoi'] is True else 'unknown' for r in result if r['is_eligible']))
    report['retained_experience'] = dict(Counter(r['experience'] for r in result if r['is_eligible']))
    report['retained_currency'] = dict(Counter(r['salary_currency'] or 'unknown' for r in result if r['is_eligible']))
    report['retained_period'] = dict(Counter(r['salary_period'] or 'unknown' for r in result if r['is_eligible']))
    report['retained_needs_review'] = sum(r['is_eligible'] and r['needs_review'] for r in result)
    report['retained_initial_year_reference'] = sum(r['is_eligible'] and r['is_initial_year_reference'] is True for r in result)
    report['accepted_closed_intervals'] = sum(r['status'] == 'accepted' and r['salary_avg_vnd_month'] is not None for r in result)
    report['occupation_counts_accepted'] = dict(Counter(r['occupation_group'] for r in result if r['status'] == 'accepted'))
    return result, columns, report

