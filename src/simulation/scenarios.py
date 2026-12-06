"""Run the home purchase simulation under three scenarios.

The scenario values live in config/simulation_scenarios.csv, one row per
(scenario, parameter), with the columns planned for M2's
financial_assumptions.csv: scenario_id, parameter, value, unit,
observed/assumed, source/date, notes.
"""

import csv
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from math import isfinite
from pathlib import Path

from src.simulation.mortgage import simulate_home_purchase

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "config" / "simulation_scenarios.csv"

SCENARIO_IDS = ("conservative", "base", "optimistic")
SCENARIO_LABELS = {"conservative": "Thận trọng", "base": "Cơ sở", "optimistic": "Lạc quan"}

# Model output used as the house price of each scenario (README_ML_FINAL.md,
# "M6 integration contract": simulate base and low/high cases).
MODEL_PRICE_FIELDS = {
    "conservative": "sensitivity_high_vnd",
    "base": "price_vnd",
    "optimistic": "sensitivity_low_vnd",
}

# Every scenario must give each parameter, in this unit.
# "%" and "%/year" values are written as percentages (7 means 7%).
PARAMETER_UNITS = {
    "annual_salary_growth": "%/year",
    "annual_house_price_growth": "%/year",
    "annual_savings_rate": "%/year",
    "down_payment_ratio": "%",
    "loan_term_months": "months",
    "promo_rate": "%/year",
    "promo_months": "months",
    "post_promo_rate": "%/year",
    "max_dti": "%",
    "transaction_fee_ratio": "%",
}
COLUMNS = ("scenario_id", "parameter", "value", "unit", "observed/assumed", "source/date", "notes")
LABELS = ("observed", "assumed")


def _round_vnd(value) -> int:
    return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def load_scenarios(path=DEFAULT_CONFIG) -> dict:
    """Read the scenario table.

    Returns {scenario_id: {"parameters": {...}, "sources": {...}}}.
    "parameters" holds numbers ready for the simulator: percentages become
    fractions (7 -> 0.07) and months become int. "sources" keeps, for each
    parameter, the value as written, its unit, observed/assumed, source/date
    and notes, so the app can show where each number comes from.
    """
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing_columns = [name for name in COLUMNS if name not in (reader.fieldnames or [])]
        if missing_columns:
            raise ValueError(f"missing columns: {missing_columns}")
        rows = list(reader)

    scenarios = {sid: {"parameters": {}, "sources": {}} for sid in SCENARIO_IDS}
    for line, row in enumerate(rows, start=2):
        sid = (row["scenario_id"] or "").strip()
        name = (row["parameter"] or "").strip()
        unit = (row["unit"] or "").strip()
        label = (row["observed/assumed"] or "").strip()
        text = (row["value"] or "").strip()
        if sid not in scenarios:
            raise ValueError(f"line {line}: unknown scenario_id {sid!r}")
        if name not in PARAMETER_UNITS:
            raise ValueError(f"line {line}: unknown parameter {name!r}")
        if name in scenarios[sid]["parameters"]:
            raise ValueError(f"line {line}: {name!r} is given twice for {sid!r}")
        if unit != PARAMETER_UNITS[name]:
            raise ValueError(f"line {line}: unit of {name!r} must be {PARAMETER_UNITS[name]!r}")
        if label not in LABELS:
            raise ValueError(f"line {line}: observed/assumed must be one of {LABELS}")
        if not (row["source/date"] or "").strip():
            raise ValueError(f"line {line}: source/date is empty")
        try:
            number = Decimal(text)
        except InvalidOperation:
            raise ValueError(f"line {line}: value {text!r} is not a number") from None
        if not number.is_finite() or number < 0:
            raise ValueError(f"line {line}: value must be finite and non-negative")
        if unit == "months":
            if number != number.to_integral_value():
                raise ValueError(f"line {line}: {name!r} must be a whole number of months")
            value = int(number)
        else:
            value = float(number / 100)
        scenarios[sid]["parameters"][name] = value
        scenarios[sid]["sources"][name] = {
            "value": text,
            "unit": unit,
            "observed/assumed": label,
            "source/date": row["source/date"].strip(),
            "notes": (row["notes"] or "").strip(),
        }

    for sid, scenario in scenarios.items():
        missing = [name for name in PARAMETER_UNITS if name not in scenario["parameters"]]
        if missing:
            raise ValueError(f"scenario {sid!r} is missing {missing}")
    return scenarios


def rate_schedule(parameters: dict) -> list:
    """Build the loan rate schedule: promo rate first, then the post-promo rate."""
    if parameters["promo_months"] == 0:
        return [(1, parameters["post_promo_rate"])]
    return [
        (parameters["promo_months"], parameters["promo_rate"]),
        (None, parameters["post_promo_rate"]),
    ]


def scenario_prices(prediction=None, manual_price=None) -> dict:
    """Return {scenario_id: house price in VND}.

    A manual price (whole VND) wins and is used for all three scenarios.
    Otherwise the model output of src.modeling_v2.predict.predict_price is used:
    conservative = sensitivity_high_vnd, base = price_vnd,
    optimistic = sensitivity_low_vnd, each rounded to whole VND.
    """
    if manual_price is not None:
        if isinstance(manual_price, bool) or not isinstance(manual_price, int):
            raise TypeError("manual_price must be a whole number of VND")
        if manual_price <= 0:
            raise ValueError("manual_price must be positive")
        return {sid: manual_price for sid in SCENARIO_IDS}
    if prediction is None:
        raise ValueError("give a model prediction or a manual price")
    prices = {}
    for sid, field in MODEL_PRICE_FIELDS.items():
        value = prediction[field]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{field} must be a number")
        if not isfinite(value) or value <= 0:
            raise ValueError(f"{field} must be finite and positive")
        prices[sid] = _round_vnd(value)
    return prices


def run_scenarios(
    prices: dict,
    monthly_income: int,
    monthly_expense: int,
    initial_savings: int,
    scenarios=None,
    **overrides,
) -> dict:
    """Run simulate_home_purchase once for each scenario.

    prices: {scenario_id: house price}, for example from scenario_prices().
    scenarios: output of load_scenarios(); the default config is read if None.
    overrides: simulate_home_purchase keyword arguments applied to every
    scenario, e.g. repayment_method="declining", min_monthly_buffer=5_000_000.
    The transaction fee is transaction_fee_ratio x the starting house price.
    Income, expense and savings are the user's own numbers, the same in all
    three scenarios.
    """
    if scenarios is None:
        scenarios = load_scenarios()
    missing = [sid for sid in SCENARIO_IDS if sid not in prices]
    if missing:
        raise ValueError(f"prices is missing {missing}")

    results = {}
    for sid in SCENARIO_IDS:
        parameters = scenarios[sid]["parameters"]
        price = prices[sid]
        arguments = {
            "down_payment_ratio": parameters["down_payment_ratio"],
            "loan_term_months": parameters["loan_term_months"],
            "rate_schedule": rate_schedule(parameters),
            "max_dti": parameters["max_dti"],
            "transaction_fee": _round_vnd(
                Decimal(price) * Decimal(str(parameters["transaction_fee_ratio"]))
            ),
            "annual_savings_rate": parameters["annual_savings_rate"],
            "annual_salary_growth": parameters["annual_salary_growth"],
            "annual_house_price_growth": parameters["annual_house_price_growth"],
        }
        arguments.update(overrides)
        results[sid] = {
            "label": SCENARIO_LABELS[sid],
            "house_price": price,
            "arguments": arguments,
            "result": simulate_home_purchase(
                price, monthly_income, monthly_expense, initial_savings, **arguments
            ),
        }
    return results


def summary_rows(results: dict) -> list[dict]:
    """One row per scenario with the three milestones and the loan, for tables."""
    rows = []
    for sid, item in results.items():
        milestones = item["result"]["milestones"]
        loan = item["result"]["loan"]
        rows.append(
            {
                "scenario_id": sid,
                "label": item["label"],
                "house_price": item["house_price"],
                "cash_month": milestones["cash"]["month"],
                "down_payment_month": milestones["down_payment"]["month"],
                "loan_status": milestones["affordable_loan"]["status"],
                "loan_month": milestones["affordable_loan"]["month"],
                "loan_amount": loan["loan_amount"] if loan else None,
                "max_payment": loan["max_payment"] if loan else None,
                "dti": loan["dti"] if loan else None,
            }
        )
    return rows
