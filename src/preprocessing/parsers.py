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


TITLE_MONEY = re.compile(
    r'(?<![\d.,])(?P<number>\d+(?:[.,](?:\d+|x+))*(?:x+)?)\s*'
    r'(?P<unit>ty|trieu|tr)(?![a-z_])')
MONEY_CONTEXTS = {
    'down_payment': (r'tra truoc|von(?: ban dau| tu co)?|thanh toan dot dau|thanh toan truoc',
                     r'chi|can|tu|khoang|hon|gan|tam|voi'),
    'discount': (r'giam(?: gia)?|chiet khau|tiet kiem|cat lo|ha chao|tang|ck',
                 r'sau|soc|cuc soc|toi|den|hon|gan|khoang|them|tiep|chao|ngay|gia'),
    'rent': (r'cho thue|tien thue|thu nhap cho thue|dong tien',
             r'duoc|dang|hien|la|dat|ve|toi|den|hon|gan|khoang|tam|chi|tu|co'),
}


def _title_money(title):
    """Separate asking totals from other amounts; never infer a missing sale price."""
    value, mentions = fold(title), []
    for match in TITLE_MONEY.finditer(value):
        token, unit = match['number'], match['unit']
        prefix, suffix = value[max(0, match.start() - 65):match.start()], value[match.end():]
        role = 'sale_total'
        if re.match(r'\s*/\s*m(?:2|²)?(?!\w)', suffix):
            role = 'unit_price'
        elif re.match(r'\s*(?:/\s*(?:thang|nam)|moi thang|thang\b)', suffix):
            role = 'rent'
        else:
            # The nearest explicit label wins; a label cannot cross another number.
            contexts = [(m.start(), name) for name, (pattern, fillers) in MONEY_CONTEXTS.items()
                        for m in re.finditer(r'\b(?:' + pattern + r')\b\s*(?:(?:' + fillers + r')\s*)*$', prefix)]
            if contexts:
                role = max(contexts)[1]
        amounts = []
        if 'x' not in token:
            try:
                amounts = [housing_number(token) * SCALE[unit]]
                if re.fullmatch(r'\d+\.\d{3}', token):
                    # Informal dot notation has two interpretations. Only the card
                    # can corroborate one; do not pick the smaller one by default.
                    amounts.append(Decimal(token) * SCALE[unit])
                    amounts = sorted(set(amounts))
            except ValueError:
                pass
        mention = {'start': match.start(), 'end': match.end(), 'token': token,
                   'unit': unit, 'role': role, 'amounts': amounts,
                   'approximate': bool(re.search(
                       r'\b(?:nhinh(?: hon)?|khoang|hon|gan|tam|tu)\s*$', prefix)),
                   'starting': bool(re.search(r'\btu\s*$', prefix))}
        if mentions:
            previous = mentions[-1]
            # "7 tỷ 650 tr" is one additive amount, not two apartment offers.
            if (previous['unit'] == 'ty' and unit in {'trieu', 'tr'}
                    and role == 'sale_total' and previous['role'] != 'unit_price'
                    and re.fullmatch(r'\s*', value[previous['end']:match.start()])
                    and len(previous['amounts']) == len(amounts) == 1
                    and Decimal(0) < amounts[0] < 10**9):
                previous['amounts'] = [previous['amounts'][0] + amounts[0]]
                previous['end'] = match.end()
                continue
        mentions.append(mention)
    return mentions


def housing_title_flags(title):
    value, flags = fold(title), set()
    mentions = _title_money(title)
    sale_totals = [m for m in mentions if m['role'] == 'sale_total']
    if any(m['starting'] and m['role'] in {'sale_total', 'unit_price'} for m in mentions):
        flags.add('starting_price')
    if any(not m['amounts'] and m['role'] in {'sale_total', 'unit_price'} for m in mentions):
        flags.add('ambiguous_title_price')
    if (len(sale_totals) > 1
            or len(re.findall(r'(?<![\w.,])\d[\d.,]*\s*m(?:2|²)', value)) > 1
            or re.search(r'\b(?:\d+\s*can|bang gia|gio hang|quy can|quy hang|chuoi can|'
                         r'tong hop (?:cac )?can(?: ho)?)\b', value)):
        flags.add('possible_multi_unit')
    if mentions and not sale_totals and any(m['role'] in {'down_payment', 'discount', 'rent'} for m in mentions):
        flags.add('sale_price_unconfirmed')
    return flags


def title_price_context_resolved(title, card_price, policy):
    """Allow reclassifying an upstream heuristic only with a corroborated total."""
    totals = [m for m in _title_money(title) if m['role'] == 'sale_total']
    return bool(card_price and len(totals) == 1 and not totals[0]['approximate']
                and any(abs(v - card_price) / card_price <= Decimal(str(policy['housing_price_mismatch_tolerance']))
                        for v in totals[0]['amounts']))


def title_money_information(title):
    return {'title_' + m['role'] + '_mentioned' for m in _title_money(title)
            if m['role'] != 'sale_total'}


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
    flex = any(not re.match(r'\s*(?:ty|trieu|tr\b|m(?:2|²)?\b)', value[m.end():])
               for m in re.finditer(r'\b\d+\s*pn\s*\+\s*\d+(?:[.,]\d+)?', value))
    if flex:
        flags.add('flex_room_count_requires_review')
    bedroom_matches = re.findall(r'\b(\d+)\s*(?:pn|phong ngu|ngu)(?=\b|\d)', value)
    if not flex and len(bedroom_matches) == 1 and bedrooms is not None and int(bedroom_matches[0]) != bedrooms:
        flags.add('title_card_bedrooms_mismatch')
    totals = [m for m in _title_money(title) if m['role'] == 'sale_total']
    if len(totals) == 1 and card_price and not totals[0]['approximate']:
        candidates = totals[0]['amounts']
        matched = any(abs(v - card_price) / card_price <= Decimal(str(policy['housing_price_mismatch_tolerance']))
                      for v in candidates)
        if len(candidates) > 1 and not matched:
            flags.add('title_price_separator_ambiguous')
        elif len(candidates) == 1 and not matched:
            flags.add('title_card_price_mismatch')
    if card_price and card_area:
        for mention in _title_money(title):
            if mention['role'] == 'unit_price' and not mention['approximate'] and len(mention['amounts']) == 1:
                actual = card_price / card_area
                tolerance = policy.get('housing_unit_price_mismatch_tolerance', policy['housing_area_mismatch_tolerance'])
                if abs(mention['amounts'][0] - actual) / actual > Decimal(str(tolerance)):
                    flags.add('title_card_unit_price_mismatch')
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

