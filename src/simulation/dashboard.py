"""Helpers for the Streamlit dashboard (app.py): unit conversion, display text, tables.

Everything here is plain Python and pandas so it can be tested without Streamlit.
Money stays in whole VND; it is converted to "triệu" / "tỷ" only for display.
"""

import copy
from decimal import ROUND_HALF_UP, Decimal
from math import isfinite

import pandas as pd

from src.simulation.scenarios import SCENARIO_IDS, SCENARIO_LABELS

UNIT_VND = {"trieu": 1_000_000, "ty": 1_000_000_000}

# One colour per scenario, used only in charts (also listed in .streamlit/config.toml).
# Orange and teal are the chart colours of shadcn/ui; the base scenario uses its near-black.
SCENARIO_COLORS = {"conservative": "#f54900", "base": "#18181b", "optimistic": "#009689"}

PARAMETER_LABELS = {
    "annual_salary_growth": "Tăng lương mỗi năm",
    "annual_house_price_growth": "Tăng giá nhà mỗi năm",
    "annual_savings_rate": "Lãi tiết kiệm mỗi năm",
    "down_payment_ratio": "Tỷ lệ trả trước",
    "loan_term_months": "Kỳ hạn vay",
    "promo_rate": "Lãi vay ưu đãi",
    "promo_months": "Thời gian ưu đãi",
    "post_promo_rate": "Lãi vay sau ưu đãi",
    "max_dti": "Ngưỡng trả nợ / thu nhập (DTI)",
    "transaction_fee_ratio": "Lệ phí trước bạ",
}


def to_vnd(amount, unit: str) -> int:
    """Convert an amount typed in "trieu" or "ty" to whole VND (ROUND_HALF_UP)."""
    if unit not in UNIT_VND:
        raise ValueError(f"unit must be one of {tuple(UNIT_VND)}")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        raise TypeError("amount must be a number")
    if not isfinite(amount) or amount < 0:
        raise ValueError("amount must be finite and non-negative")
    value = Decimal(str(amount)) * UNIT_VND[unit]
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _vn_number(value: float, decimals: int) -> str:
    """Format with Vietnamese separators: 1.234,5 (dot for thousands, comma for decimals)."""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def format_vnd(value) -> str:
    """Short display of a VND amount: '4,22 tỷ', '21,8 triệu' or '950.000 đ'."""
    if value is None:
        return "–"
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000_000:
        return f"{sign}{_vn_number(value / 1_000_000_000, 2)} tỷ"
    if value >= 1_000_000:
        return f"{sign}{_vn_number(value / 1_000_000, 1)} triệu"
    return f"{sign}{_vn_number(value, 0)} đ"


def duration_text(month: int) -> str:
    """21 -> '1 năm 9 tháng', 24 -> '2 năm', 5 -> '5 tháng'."""
    years, months = divmod(month, 12)
    parts = []
    if years:
        parts.append(f"{years} năm")
    if months:
        parts.append(f"{months} tháng")
    return " ".join(parts)


def format_months(month) -> str:
    """'Ngay bây giờ', 'Tháng 21 (1 năm 9 tháng)' or 'Không đạt'."""
    if month is None:
        return "Không đạt"
    if month == 0:
        return "Ngay bây giờ"
    return f"Tháng {month} ({duration_text(month)})"


def loan_milestone_text(milestone: dict, max_months: int) -> str:
    """Table text for the affordable-loan milestone, including why it was not reached."""
    status = milestone["status"]
    if status == "reached":
        return format_months(milestone["month"])
    if status == "cash_first":
        return "Không (đủ tiền mua thẳng trước)"
    return f"Không đạt trong {max_months // 12} năm"


def short_duration(milestone: dict, max_months: int) -> str:
    """Short value for a result card: '1 năm 9 tháng', 'Ngay', 'Không' or 'Hơn 30 năm'."""
    month = milestone["month"]
    if month == 0:
        return "Ngay"
    if month is not None:
        return duration_text(month)
    if milestone.get("status") == "cash_first":
        return "Không"
    return f"Hơn {max_months // 12} năm"


def headline_parts(results: dict, max_months: int) -> tuple:
    """Big answer and one short line under it, for the base scenario."""
    milestones = results["base"]["result"]["milestones"]
    loan_month = milestones["affordable_loan"]["month"]
    cash_month = milestones["cash"]["month"]
    if loan_month == 0:
        return "Ngay bây giờ", "bạn đã vay mua được căn này."
    if loan_month is not None:
        return duration_text(loan_month), "nữa là vay mua được căn này."
    if cash_month == 0:
        return "Ngay bây giờ", "bạn đã đủ tiền mua thẳng căn này."
    if cash_month is not None:
        return duration_text(cash_month), "nữa là đủ tiền mua thẳng (vay thì chưa trả nổi)."
    return f"Hơn {max_months // 12} năm", "vẫn chưa mua được căn này."


def format_percent(value, decimals: int = 1) -> str:
    """0.4086 -> '40,9%'."""
    if value is None:
        return "–"
    return f"{_vn_number(value * 100, decimals)}%"


def shift_post_promo_rate(scenarios: dict, points: float) -> dict:
    """Return a copy of the scenarios with the post-promo loan rate raised by `points`.

    Stress test: 1.5 means 1.5 percentage points higher (10.75% -> 12.25%).
    """
    if isinstance(points, bool) or not isinstance(points, (int, float)):
        raise TypeError("points must be a number")
    if not isfinite(points) or points < 0:
        raise ValueError("points must be finite and non-negative")
    shifted = copy.deepcopy(scenarios)
    for scenario in shifted.values():
        rate = Decimal(str(scenario["parameters"]["post_promo_rate"]))
        scenario["parameters"]["post_promo_rate"] = float(rate + Decimal(str(points)) / 100)
    return shifted


def comparison_frame(results: dict) -> pd.DataFrame:
    """One column per scenario, one row per key number (like a lender's comparison table)."""
    columns = {}
    for sid in SCENARIO_IDS:
        item = results[sid]
        milestones = item["result"]["milestones"]
        loan = item["result"]["loan"]
        args = item["arguments"]
        max_months = args.get("max_months", 600)
        columns[SCENARIO_LABELS[sid]] = {
            "Giá nhà hôm nay": format_vnd(item["house_price"]),
            "Đủ tiền trả trước": format_months(milestones["down_payment"]["month"]),
            "Vay được và trả nổi": loan_milestone_text(milestones["affordable_loan"], max_months),
            "Mua thẳng bằng tiền mặt": format_months(milestones["cash"]["month"]),
            "Giá nhà lúc vay": format_vnd(loan["house_price"]) if loan else "–",
            "Tiền trả trước + phí": (
                format_vnd(loan["down_payment"] + loan["transaction_fee"]) if loan else "–"
            ),
            "Khoản vay": format_vnd(loan["loan_amount"]) if loan else "–",
            "Trả cao nhất mỗi tháng": format_vnd(loan["max_payment"]) if loan else "–",
            "Trả nợ / thu nhập (DTI)": (
                f"{format_percent(loan['dti'])} (ngưỡng {format_percent(args['max_dti'], 0)})"
                if loan
                else f"ngưỡng {format_percent(args['max_dti'], 0)}"
            ),
            "Tổng tiền lãi": format_vnd(loan["total_interest"]) if loan else "–",
        }
    return pd.DataFrame(columns)


def savings_frame(item: dict) -> pd.DataFrame:
    """Long table for the savings chart of one scenario.

    Lines: savings, money needed for the down payment (+ fee) and money needed
    to buy in cash (+ fee), per month, in billions of VND.
    """
    args = item["arguments"]
    ratio = Decimal(str(args["down_payment_ratio"]))
    fee = args.get("transaction_fee", 0)
    rows = []
    for row in item["result"]["history"]:
        down_payment = int(
            (Decimal(row["house_price"]) * ratio).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        )
        year = row["month"] / 12
        for line, value in (
            ("Tiết kiệm", row["savings"]),
            ("Cần trả trước", down_payment + fee),
            ("Cần mua thẳng", row["target_price"]),
        ):
            rows.append({"Năm": year, "Đường": line, "Tỷ VND": value / 1e9})
    return pd.DataFrame(rows)


def yearly_schedule_frame(loan: dict) -> pd.DataFrame:
    """Repayment schedule summed by loan year (principal, interest, balance at year end)."""
    rows = {}
    for item in loan["schedule"]:
        year = (item["month"] - 1) // 12 + 1
        row = rows.setdefault(year, {"Năm vay": year, "Trả gốc": 0, "Trả lãi": 0, "Tổng trả": 0})
        row["Trả gốc"] += item["principal"]
        row["Trả lãi"] += item["interest"]
        row["Tổng trả"] += item["payment"]
        row["Dư nợ cuối năm"] = item["balance"]
    return pd.DataFrame(list(rows.values()))


def _display_value(name: str, value) -> str:
    if name in ("loan_term_months", "promo_months"):
        return f"{value} tháng"
    text = _vn_number(value * 100, 2)
    return text.rstrip("0").rstrip(",") + "%"


def assumptions_frame(scenarios: dict) -> pd.DataFrame:
    """Every scenario value with its observed/assumed label, source and notes."""
    rows = []
    for sid in SCENARIO_IDS:
        scenario = scenarios[sid]
        for name, value in scenario["parameters"].items():
            source = scenario["sources"].get(name, {})
            rows.append(
                {
                    "Kịch bản": SCENARIO_LABELS[sid],
                    "Tham số": PARAMETER_LABELS.get(name, name),
                    "Giá trị": _display_value(name, value),
                    "Loại": (
                        "Quan sát" if source.get("observed/assumed") == "observed" else "Giả định"
                    ),
                    "Nguồn": source.get("source/date", ""),
                    "Ghi chú": source.get("notes", ""),
                }
            )
    return pd.DataFrame(rows)
