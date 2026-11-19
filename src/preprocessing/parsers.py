"""Domain parsing with explicit uncertainty; no imputation of unobserved amounts."""

import re
from decimal import Decimal

from .common import fold, text
from .source_job_parsers import number, parse_experience, parse_location, parse_salary

MONEY = r'(\d+(?:[.,]\d+)*)\s*(ty|trieu|tr|nghin|ngan|k|vnd|dong)'
SCALE = {'ty': 10**9, 'trieu': 10**6, 'tr': 10**6, 'nghin': 1000,
         'ngan': 1000, 'k': 1000, 'vnd': 1, 'dong': 1}


def housing_number(value):
    # Batdongsan card fields use comma as decimal separator, unlike USD salaries.
    if ',' in value:
        if value.count(',') != 1:
            raise ValueError('Ambiguous housing number')
        whole, fraction = value.split(',')
        if not fraction.isdigit() or not re.fullmatch(r'\d+|\d{1,3}(?:\.\d{3})+', whole):
            raise ValueError('Malformed housing number')
        return Decimal(whole.replace('.', '') + '.' + fraction)
    return number(value)


def price(value):
    value = fold(value)
    if not value or re.search(r'thoa thuan|/\s*m|\btu\b|\bden\b|\btoi\b', value):
        return None
    # Accept one amount or an additive amount such as 5 ty 500 trieu, not a range.
    if not re.fullmatch(MONEY + r'(?:\s+' + MONEY + r')*', value):
        return None
    try:
        result = sum((housing_number(n) * SCALE[u] for n, u in re.findall(MONEY, value)), Decimal(0))
        return result if result > 0 else None
    except ValueError:
        return None


def area(value):
    match = re.fullmatch(r'(\d+(?:[.,]\d+)*)\s*m(?:2|²)', text(value), re.I)
    if not match:
        return None
    try:
        result = housing_number(match[1])
        return result if result > 0 else None
    except ValueError:
        return None


def rooms(value):
    match = re.fullmatch(r'(\d+)\s*(?:pn|phong ngu|phong tam|wc|phong|phong ve sinh)?', fold(value))
    return int(match[1]) if match and 0 < int(match[1]) <= 30 else None


def place_name(value):
    # Strip label prefixes only; do not infer equivalence across boundary changes.
    return re.sub(r'^(?:Q\.|H\.|P\.|X\.|Quận\s+|Huyện\s+|Phường\s+|Xã\s+)\s*', '', text(value), flags=re.I)


def housing_title_flags(title):
    value = fold(title)
    flags = set()
    if re.search(r'\b(?:chi )?tu\s*\d[\d.,]*\s*(?:ty|trieu)', value):
        flags.add('starting_price')
    if (len(re.findall(r'\d[\d.,]*\s*(?:ty|trieu|tr\b)', value)) > 1
            or len(re.findall(r'\d[\d.,]*\s*m(?:2|²)', value)) > 1
            or re.search(r'\b\d+\s*can\b|bang gia|gio hang|quy can|quy hang', value)):
        flags.add('possible_multi_unit')
    return flags


def title_card_conflicts(title, card_price, card_area, bedrooms, policy):
    """Review strong text/card conflicts; approximate prices are not exact evidence."""
    value = fold(title)
    flags = set()
    area_matches = re.findall(r'(?<![\w.,])(\d+(?:[.,]\d+)*)\s*m(?:2|²)?(?![\w²])', value)
    if len(area_matches) == 1 and card_area:
        try:
            title_area = housing_number(area_matches[0])
            if title_area > 0 and abs(title_area - card_area) / card_area > Decimal(str(policy['housing_area_mismatch_tolerance'])):
                flags.add('title_card_area_mismatch')
        except ValueError:
            flags.add('title_area_ambiguous')
    flex = re.search(r'\b\d+\s*pn\s*\+\s*\d+', value)
    if flex:
        flags.add('flex_room_count_requires_review')
    bedroom_matches = re.findall(r'\b(\d+)\s*(?:pn|phong ngu|ngu)(?=\b|\d)', value)
    if not flex and len(bedroom_matches) == 1 and bedrooms is not None and int(bedroom_matches[0]) != bedrooms:
        flags.add('title_card_bedrooms_mismatch')
    price_matches = re.findall(r'(?<![\w.,])(\d+(?:[.,]\d+)*)\s*ty\b', value)
    approximate = re.search(r'nhinh|khoang|hon|gan|\btu\b|cat lo|chiet khau|tra truoc|tiet kiem', value)
    if len(price_matches) == 1 and card_price and not approximate:
        token = price_matches[0]
        # A single dot with three trailing digits in informal titles is ambiguous.
        if re.fullmatch(r'\d+[.,]\d{3}', token):
            flags.add('title_price_separator_ambiguous')
        else:
            try:
                title_price = housing_number(token) * 10**9
                if abs(title_price - card_price) / card_price > Decimal(str(policy['housing_price_mismatch_tolerance'])):
                    flags.add('title_card_price_mismatch')
            except ValueError:
                flags.add('title_price_separator_ambiguous')
    return flags


def salary_metadata(salary_text):
    value = fold(salary_text)
    has_period = bool(re.search(r'\b(?:thang|nam|ngay|gio|months?|monthly|years?|yearly|annually|days?|daily|hours?|hourly)\b', value))
    basis = 'unknown'
    if re.search(r'\bthoa thuan\b|negotiable', value):
        basis = 'negotiable'
    elif re.search(r'hoa hong|commission', value):
        basis = 'commission'
    elif re.search(r'tong thu nhap|total|thu nhap', value):
        basis = 'total'
    elif re.search(r'co ban|luong cung|base', value):
        basis = 'base'
    return {'salary_period_basis': 'explicit' if has_period else 'assumed_month',
            'salary_type': basis,
            'salary_tax_basis': 'net' if re.search(r'\bnet\b', value) else 'gross' if re.search(r'\bgross\b', value) else 'unknown'}


def has_salary_label(value):
    """A monetary amount is a label even when zero, foreign, hourly or unparsed.

    Negotiable/unpaid text without an amount is not a numeric salary label.
    This evidence test is intentionally separate from successful normalization.
    """
    value = fold(value)
    amount = r'\d+(?:[.,]\d+)*'
    unit = r'(?:trieu|tr\b|nghin|ngan|k\b|ty\b|vnd\b|dong\b|usd\b|eur\b|[$€₫])'
    return bool(re.search(amount + r'\s*' + unit, value)
                or re.search(r'(?:usd\b|eur\b|vnd\b|[$€₫])\s*' + amount, value))


OCCUPATIONS = [
    ('software_data', r'lap trinh|phan mem|developer|software|data (?:engineer|analyst|scientist)|kiem thu|tester'),
    ('sales_customer_service', r'kinh doanh|ban hang|sales|telesales|cham soc khach hang|tu van'),
    ('marketing_content', r'marketing|content|truyen thong|quang cao|seo'),
    ('accounting_finance', r'ke toan|kiem toan|tai chinh|accountant|finance'),
    ('hr_administration', r'nhan su|hanh chinh|tuyen dung|human resources'),
    ('engineering_manufacturing', r'ky su|co khi|dien tu|san xuat|bao tri|xay dung'),
    ('logistics_operations', r'logistics|kho van|xuat nhap khau|thu mua|van hanh'),
    ('education', r'giao vien|giang vien|tro giang|teacher'),
    ('design', r'thiet ke|designer|do hoa'),
]


def occupation(title):
    matches = [name for name, pattern in OCCUPATIONS if re.search(pattern, fold(title))]
    # A heuristic occupation group is not the employer's observed industry.
    return matches[0] if len(matches) == 1 else 'unknown', 'title_keyword' if len(matches) == 1 else 'unresolved'

