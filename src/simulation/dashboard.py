"""Helpers for the Streamlit dashboard (app.py): unit conversion, display text, tables.

Everything here is plain Python and pandas so it can be tested without Streamlit.
Money stays in whole VND; millions and billions are used only for display.
"""

import copy
from decimal import ROUND_HALF_UP, Decimal
from math import isfinite

import pandas as pd

from src.simulation.mortgage import build_repayment_schedule, simulate_home_purchase
from src.simulation.scenarios import SCENARIO_IDS, rate_schedule

UNIT_VND = {"trieu": 1_000_000, "ty": 1_000_000_000}

# Wording (team leader's plan, F04): the loan milestone is a check under the stated
# assumptions, not a bank approval.
LOAN_MILESTONE_LABEL = "Affordable mortgage (simulated)"
CASH_FIRST_TEXT = "Cash purchase first"

# Display labels are separate from the simulator's identifiers and source data.
SCENARIO_LABELS = {"conservative": "Conservative", "base": "Base", "optimistic": "Optimistic"}
SCENARIO_COLORS = {"conservative": "#99600e", "base": "#ab172e", "optimistic": "#08776e"}

PARAMETER_LABELS = {
    "annual_salary_growth": "Annual salary growth",
    "annual_house_price_growth": "Annual house price growth",
    "annual_savings_rate": "Annual savings interest",
    "down_payment_ratio": "Minimum down payment",
    "loan_term_months": "Loan term",
    "promo_rate": "Promotional loan rate",
    "promo_months": "Promotional period",
    "post_promo_rate": "Post-promotion loan rate",
    "max_dti": "Debt-to-income limit (DTI)",
    "transaction_fee_ratio": "Registration fee",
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


def _number(value: float, decimals: int) -> str:
    """English thousands and decimal separators."""
    return f"{value:,.{decimals}f}"


def format_vnd(value) -> str:
    """Display VND as '4.22 billion VND', '21.8 million VND' or '950,000 VND'."""
    if value is None:
        return "–"
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000_000:
        return f"{sign}{_number(value / 1_000_000_000, 2)} billion VND"
    if value >= 1_000_000:
        return f"{sign}{_number(value / 1_000_000, 1)} million VND"
    return f"{sign}{_number(value, 0)} VND"


def duration_text(month: int) -> str:
    """21 -> '1 year 9 months', 24 -> '2 years', 5 -> '5 months'."""
    years, months = divmod(month, 12)
    parts = []
    if years:
        parts.append(f"{years} year" + ("s" if years != 1 else ""))
    if months:
        parts.append(f"{months} month" + ("s" if months != 1 else ""))
    return " ".join(parts)


def format_months(month) -> str:
    """'Today', 'Month 21 (1 year 9 months)' or 'Not reached'."""
    if month is None:
        return "Not reached"
    if month == 0:
        return "Today"
    return f"Month {month} ({duration_text(month)})"


def loan_milestone_text(milestone: dict, max_months: int) -> str:
    """Table text for the affordable-loan milestone, including why it was not reached."""
    status = milestone["status"]
    if status == "reached":
        return format_months(milestone["month"])
    if status == "cash_first":
        return CASH_FIRST_TEXT
    return f"Not within {duration_text(max_months)}"


def short_duration(milestone: dict, max_months: int) -> str:
    """Short value for a result card.

    '1 year 9 months', 'Today', 'Cash purchase first' or 'Not within 30 years'.
    """
    month = milestone["month"]
    if month == 0:
        return "Today"
    if month is not None:
        return duration_text(month)
    if milestone.get("status") == "cash_first":
        return CASH_FIRST_TEXT
    return f"Not within {duration_text(max_months)}"


def headline_parts(results: dict, max_months: int) -> tuple:
    """Big answer and one short line under it, for the base scenario."""
    milestones = results["base"]["result"]["milestones"]
    loan_month = milestones["affordable_loan"]["month"]
    cash_month = milestones["cash"]["month"]
    if loan_month == 0:
        return "Today", "The simulated mortgage repayment criteria are met."
    if loan_month is not None:
        return duration_text(loan_month), "Until the simulated mortgage repayment criteria are met."
    if cash_month == 0:
        return "Today", "Enough savings for the price, fees and cash reserve."
    if cash_month is not None:
        return (
            duration_text(cash_month),
            "Until the cash target is reached, before a mortgage meets the repayment criteria.",
        )
    return (
        f"Not within {duration_text(max_months)}",
        "Neither purchase option meets the criteria within this simulation horizon.",
    )


def format_percent(value, decimals: int = 1) -> str:
    """0.4086 -> '40.9%'."""
    if value is None:
        return "–"
    return f"{_number(value * 100, decimals)}%"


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
            "Current house price": format_vnd(item["house_price"]),
            "Down payment ready": format_months(milestones["down_payment"]["month"]),
            LOAN_MILESTONE_LABEL: loan_milestone_text(milestones["affordable_loan"], max_months),
            "Full cash purchase": format_months(milestones["cash"]["month"]),
            "House price at mortgage purchase": format_vnd(loan["house_price"]) if loan else "–",
            "Minimum down payment": format_vnd(loan["minimum_down_payment"]) if loan else "–",
            "Actual down payment + fees": (
                format_vnd(loan["down_payment"] + loan["transaction_fee"]) if loan else "–"
            ),
            "Loan amount": format_vnd(loan["loan_amount"]) if loan else "–",
            "Peak monthly payment": format_vnd(loan["max_payment"]) if loan else "–",
            "Debt-to-income ratio (DTI)": (
                f"{format_percent(loan['dti'])} (limit {format_percent(args['max_dti'], 0)})"
                if loan
                else f"limit {format_percent(args['max_dti'], 0)}"
            ),
            "Total interest": format_vnd(loan["total_interest"]) if loan else "–",
        }
    return pd.DataFrame(columns)


def savings_frame(item: dict) -> pd.DataFrame:
    """Long table for the savings chart of one scenario.

    Lines: savings, money needed for the minimum down payment (+ fee + reserve)
    and money needed to buy in cash (+ fee + reserve), per month, in billions of VND.
    """
    args = item["arguments"]
    ratio = Decimal(str(args["down_payment_ratio"]))
    reserve = args.get("reserve", 0)
    rows = []
    for row in item["result"]["history"]:
        down_payment = int(
            (Decimal(row["house_price"]) * ratio).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        )
        year = row["month"] / 12
        for line, value in (
            ("Savings", row["savings"]),
            ("Down payment target", down_payment + row["transaction_fee"] + reserve),
            ("Cash purchase target", row["target_price"]),
        ):
            rows.append({"Year": year, "Series": line, "Billion VND": value / 1e9})
    return pd.DataFrame(rows)


def yearly_schedule_frame(loan: dict) -> pd.DataFrame:
    """Repayment schedule summed by loan year (principal, interest, balance at year end)."""
    rows = {}
    for item in loan["schedule"]:
        year = (item["month"] - 1) // 12 + 1
        row = rows.setdefault(year, {"Loan year": year, "Principal": 0, "Interest": 0, "Total payment": 0})
        row["Principal"] += item["principal"]
        row["Interest"] += item["interest"]
        row["Total payment"] += item["payment"]
        row["Year-end balance"] = item["balance"]
    return pd.DataFrame(list(rows.values()))


def _display_value(name: str, value) -> str:
    if name in ("loan_term_months", "promo_months"):
        return f"{value} months"
    text = _number(value * 100, 2)
    return text.rstrip("0").rstrip(".") + "%"


def assumptions_frame(scenarios: dict, changed=(), rate_shift=0.0) -> pd.DataFrame:
    """Every scenario value with its observed/assumed label, source and notes.

    changed: base-scenario parameter names the user typed in the app (see
    with_base_inputs); they are labelled "Your input" instead of the config source.
    """
    scenarios = shift_post_promo_rate(scenarios, rate_shift)
    rows = []
    for sid in SCENARIO_IDS:
        scenario = scenarios[sid]
        for name, value in scenario["parameters"].items():
            source = scenario["sources"].get(name, {})
            if sid == "base" and name in changed:
                kind, origin, notes = "Your input", "Entered in the app", "Overrides the configured value"
            else:
                kind = "Observed" if source.get("observed/assumed") == "observed" else "Assumed"
                origin, notes = source.get("source/date", ""), source.get("notes", "")
            if rate_shift and name == "post_promo_rate":
                kind = "Stress test"
                notes = f"Includes +{rate_shift:g} percentage points. {notes}"
            rows.append(
                {
                    "Scenario": SCENARIO_LABELS[sid],
                    "Parameter": PARAMETER_LABELS.get(name, name),
                    "Value": _display_value(name, value),
                    "Type": kind,
                    "Source": origin,
                    "Notes": notes,
                }
            )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- Inputs typed in the app
# Base-scenario values the user can change (Project Description, section 4.4).
BASE_INPUTS = (
    "annual_salary_growth",
    "annual_house_price_growth",
    "down_payment_ratio",
    "promo_rate",
    "promo_months",
    "post_promo_rate",
    "loan_term_months",
    "max_dti",
    "annual_savings_rate",
    "transaction_fee_ratio",
)


def from_percent(value) -> float:
    """A percentage typed in the app as a fraction: 7.5 -> 0.075 (no float noise)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("value must be a number")
    if not isfinite(value) or value < 0:
        raise ValueError("value must be finite and non-negative")
    return float(Decimal(str(value)) / 100)


def with_base_inputs(scenarios: dict, values: dict) -> tuple:
    """Return (copy of scenarios with the base scenario using `values`, changed names).

    values: {parameter: value} in config units, i.e. fractions for rates and
    ratios (0.07) and whole months for promo_months and loan_term_months.
    The conservative and optimistic scenarios stay as in the config.
    """
    unknown = sorted(set(values) - set(BASE_INPUTS))
    if unknown:
        raise ValueError(f"cannot change {unknown}")
    result = copy.deepcopy(scenarios)
    parameters = result["base"]["parameters"]
    changed = []
    for name, value in values.items():
        if name in ("promo_months", "loan_term_months"):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be a whole number of months")
            if value < (0 if name == "promo_months" else 1):
                raise ValueError(f"{name} is too small")
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be a number")
            if not isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
            if name in ("down_payment_ratio", "max_dti") and not 0 < value <= 1:
                raise ValueError(f"{name} must be in (0, 1]")
            if name == "transaction_fee_ratio" and value >= 1:
                raise ValueError("transaction_fee_ratio must be below 1")
        if value != parameters[name]:
            changed.append(name)
        parameters[name] = value
    return result, changed


# ---------------------------------------------------------------- Loan test and districts
def highest_payment(loan_amount: int, parameters: dict, method: str = "annuity") -> int:
    """Highest monthly payment over the whole loan (after the promotion ends)."""
    schedule = build_repayment_schedule(
        loan_amount, rate_schedule(parameters), parameters["loan_term_months"], method
    )
    return max(row["payment"] for row in schedule)


def loan_income_needed(house_price: int, parameters: dict, method: str = "annuity") -> int:
    """Monthly income that passes the DTI test for this price today.

    = highest payment of a loan of (1 - down payment ratio) x price, divided by max_dti.
    The down payment must still be saved; the minimum monthly buffer is not included.
    """
    down_payment = Decimal(house_price) * Decimal(str(parameters["down_payment_ratio"]))
    loan = house_price - int(down_payment.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    payment = highest_payment(loan, parameters, method)
    needed = Decimal(payment) / Decimal(str(parameters["max_dti"]))
    return int(needed.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def simulate_base(house_price, monthly_income, monthly_expense, initial_savings, scenarios,
                  **overrides) -> dict:
    """Run only the base scenario, with the same arguments as run_scenarios.

    Used for the district comparison, where only the base scenario is shown.
    """
    parameters = scenarios["base"]["parameters"]
    arguments = {
        "down_payment_ratio": parameters["down_payment_ratio"],
        "loan_term_months": parameters["loan_term_months"],
        "rate_schedule": rate_schedule(parameters),
        "max_dti": parameters["max_dti"],
        "transaction_fee_rate": parameters["transaction_fee_ratio"],
        "annual_savings_rate": parameters["annual_savings_rate"],
        "annual_salary_growth": parameters["annual_salary_growth"],
        "annual_house_price_growth": parameters["annual_house_price_growth"],
    }
    arguments.update(overrides)
    return simulate_home_purchase(
        house_price, monthly_income, monthly_expense, initial_savings, **arguments
    )


def largest_wards(locations: dict) -> dict:
    """{district: ward label with the most training rows}; ties go alphabetically."""
    return {
        district: min(wards, key=lambda ward: (-wards[ward]["n"], ward))
        for district, wards in locations.items()
    }


def district_frame(rows: list, max_months: int) -> pd.DataFrame:
    """Table of the district comparison, cheapest first.

    rows: dicts with district, ward, price, selected, milestones (base scenario)
    and income_needed.
    """
    table = []
    for row in sorted(rows, key=lambda item: item["price"]):
        milestones = row["milestones"]
        name = row["district"] + (" (selected)" if row["selected"] else "")
        table.append(
            {
                "District": name,
                "Ward": row["ward"],
                "Model estimate": format_vnd(row["price"]),
                "Down payment ready": short_duration(milestones["down_payment"], max_months),
                "Affordable mortgage": short_duration(milestones["affordable_loan"], max_months),
                "Cash purchase": short_duration(milestones["cash"], max_months),
                "Minimum income (DTI)": format_vnd(row["income_needed"]),
            }
        )
    return pd.DataFrame(table)


DISTRICT_MILESTONES = (
    ("Down payment ready", "down_payment"),
    ("Affordable mortgage", "affordable_loan"),
    ("Cash purchase", "cash"),
)


def district_chart_frame(rows: list, max_months: int) -> pd.DataFrame:
    """Long table for the district chart: years to the down payment, the loan test and cash.

    A milestone not reached is drawn at the horizon and marked Reached = False
    (an empty marker in the app, not a result at that year). When cash comes
    first, the loan milestone has no point (Status says so in the table).
    """
    table = []
    for order, row in enumerate(sorted(rows, key=lambda item: item["price"])):
        for label, key in DISTRICT_MILESTONES:
            milestone = row["milestones"][key]
            month = milestone["month"]
            status = milestone.get("status", "reached" if month is not None else "not_reached")
            if status == "cash_first":
                continue
            table.append(
                {
                    "District": row["district"],
                    "Order": order,
                    "Milestone": label,
                    "Year": (max_months if month is None else month) / 12,
                    "Reached": month is not None,
                    "Status": "Reached" if month is not None else f"Not within {duration_text(max_months)}",
                    "Selected": row["selected"],
                    "Time": short_duration(milestone, max_months),
                }
            )
    return pd.DataFrame(
        table,
        columns=["District", "Order", "Milestone", "Year", "Reached", "Status", "Selected", "Time"],
    )


def loan_if_bought(row: dict, arguments: dict) -> int:
    """Loan needed to buy at this history row, with the run's down payment rule.

    Minimum mode (default): the available savings A = savings - fee - reserve go
    into the down payment, but never less than the minimum ratio x price (before
    that, the minimum is shown) and never more than the price. Fixed mode: the
    loan is always (1 - ratio) x price.
    """
    price = row["house_price"]
    ratio = Decimal(str(arguments["down_payment_ratio"]))
    minimum = int((Decimal(price) * ratio).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if arguments.get("down_payment_mode", "minimum") == "fixed":
        return price - minimum
    available = max(
        0, row["savings"] - row["transaction_fee"] - arguments.get("reserve", 0)
    )
    return price - min(price, max(available, minimum))


def income_frame(item: dict) -> pd.DataFrame:
    """Long table for the income chart of one scenario (million VND per month).

    Lines: take-home income ("Income"), the most the DTI rule allows for
    repayment ("DTI repayment ceiling" = max_dti x income) and the highest payment of the
    loan needed to buy the house at that month's price and savings ("Payment if
    buying that month", see loan_if_bought). The DTI ceiling is not the only
    condition: the payment must also leave the minimum buffer after that
    month's expenses ("Budget repayment ceiling" = income - expense - buffer), and the
    minimum down payment must be saved. Expenses and the fee are those of each
    month (they can grow). History stops at the cash month, so month 0 (no cash
    flow yet) is left out.
    """
    args = item["arguments"]
    probe = 10_000_000_000  # highest payment per VND borrowed, from a large loan
    schedule = build_repayment_schedule(
        probe, args["rate_schedule"], args["loan_term_months"],
        args.get("repayment_method", "annuity"),
    )
    ratio = Decimal(max(row["payment"] for row in schedule)) / probe
    dti = Decimal(str(args["max_dti"]))
    buffer = args.get("min_monthly_buffer", 0)
    rows = []
    for row in item["result"]["history"][1:]:
        year = row["month"] / 12
        for line, value in (
            ("Income", Decimal(row["income"])),
            ("DTI repayment ceiling", dti * row["income"]),
            ("Budget repayment ceiling", Decimal(row["income"] - row["expense"] - buffer)),
            ("Payment if buying that month", ratio * loan_if_bought(row, args)),
        ):
            rows.append({"Year": year, "Series": line, "Million VND": float(value) / 1e6})
    return pd.DataFrame(rows, columns=["Year", "Series", "Million VND"])


def loan_kpis(item: dict) -> list:
    """[(label, value)] for the loan of one scenario, or [] when there is no loan.

    Team plan U03: price at purchase, minimum and actual down payment, loan,
    first and highest payment, DTI and money left each month.
    """
    loan = item["result"]["loan"]
    if loan is None:
        return []
    args = item["arguments"]
    buffer = args.get("min_monthly_buffer", 0)
    left = format_vnd(loan["monthly_buffer"])
    if buffer:
        left += f" (minimum {format_vnd(buffer)})"
    return [
        ("Purchase in", duration_text(loan["month"]) if loan["month"] else "Today"),
        ("Price at purchase", format_vnd(loan["house_price"])),
        ("Minimum down payment", format_vnd(loan["minimum_down_payment"])),
        ("Actual down payment", format_vnd(loan["down_payment"])),
        ("Purchase fee", format_vnd(loan["transaction_fee"])),
        ("Loan amount", format_vnd(loan["loan_amount"])),
        ("First payment", format_vnd(loan["first_payment"])),
        ("Peak payment", format_vnd(loan["max_payment"])),
        (f"Debt-to-income ratio (limit {format_percent(args['max_dti'], 0)})", format_percent(loan["dti"])),
        ("Monthly buffer", left),
    ]


def loan_gap_text(item: dict, max_months: int) -> str:
    """Why a scenario has no loan, naming the condition that fails (team plan U03).

    Empty when the loan passes. For 'not reached', the last simulated month is
    checked: minimum down payment, DTI ceiling and the monthly buffer.
    """
    result = item["result"]
    milestones = result["milestones"]
    status = milestones["affordable_loan"]["status"]
    horizon = duration_text(max_months)
    if status == "reached":
        return ""
    if status == "cash_first":
        return (
            f"{CASH_FIRST_TEXT}: by {format_months(milestones['cash']['month']).lower()}, "
            "savings cover the price, fees and cash reserve, so no mortgage is needed."
        )
    if milestones["down_payment"]["month"] is None:
        return f"Not within {horizon}: the minimum down payment target is not reached."
    args = item["arguments"]
    row = result["history"][-1]
    loan_amount = loan_if_bought(row, args)
    schedule = build_repayment_schedule(
        loan_amount, args["rate_schedule"], args["loan_term_months"],
        args.get("repayment_method", "annuity"),
    )
    payment = max(item["payment"] for item in schedule)
    ceiling = int(Decimal(str(args["max_dti"])) * row["income"])
    left = row["income"] - row["expense"] - payment
    buffer = args.get("min_monthly_buffer", 0)
    minimum = int(
        (Decimal(row["house_price"]) * Decimal(str(args["down_payment_ratio"]))).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )
    available = row["savings"] - row["transaction_fee"] - args.get("reserve", 0)
    reasons = []
    if available < minimum:
        reasons.append(f"available savings of {format_vnd(max(available, 0))} are below the minimum down payment of {format_vnd(minimum)}")
    if payment > ceiling:
        reasons.append(
            f"peak payment of {format_vnd(payment)} exceeds the DTI ceiling of {format_vnd(ceiling)}"
        )
    if left < buffer:
        reasons.append(f"the monthly buffer of {format_vnd(left)} is below the required {format_vnd(buffer)}")
    detail = "; ".join(reasons) if reasons else "the mortgage does not meet the repayment criteria"
    return (
        f"Not within {horizon}. In the final simulated month (month {row['month']}): "
        f"loan of {format_vnd(loan_amount)}, {detail}."
    )


def deficit_month(results: dict):
    """First month any scenario's savings go below zero, or None (team plan F09)."""
    months = [
        row["month"]
        for item in results.values()
        for row in item["result"]["history"]
        if row["savings"] < 0
    ]
    return min(months) if months else None
