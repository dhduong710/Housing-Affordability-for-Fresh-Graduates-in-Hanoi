"""Simulate buying an apartment with a down payment and a bank loan."""

from decimal import ROUND_HALF_UP, Decimal
from math import isfinite

from src.simulation.financial_simulator import simulate_cash_purchase

REPAYMENT_METHODS = ("annuity", "declining")


def _round_vnd(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _check_whole_vnd(name: str, value, allow_zero: bool = True) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be a whole number of VND")
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(f"{name} must be {'non-negative' if allow_zero else 'positive'}")


def _check_months(name: str, value) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be a positive integer")
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")


def _check_rate(name: str, value) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    if not isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and non-negative")


def monthly_payment(principal: int, annual_rate: float, months: int) -> int:
    """Return the equal monthly instalment (annuity), rounded to whole VND.

    A = L x r / (1 - (1 + r)^(-n)) with r = annual_rate / 12; if r = 0, A = L / n.
    """
    _check_whole_vnd("principal", principal)
    _check_rate("annual_rate", annual_rate)
    _check_months("months", months)
    rate = Decimal(str(annual_rate)) / 12
    if rate == 0:
        return _round_vnd(Decimal(principal) / months)
    return _round_vnd(Decimal(principal) * rate / (1 - (1 + rate) ** (-months)))


def _monthly_rates(rate_schedule, months: int) -> list[float]:
    """Expand [(months, annual_rate), ...] to one annual rate per month."""
    if not isinstance(rate_schedule, (list, tuple)) or not rate_schedule:
        raise ValueError("rate_schedule must be a non-empty list of (months, rate)")
    rates = []
    for index, stage in enumerate(rate_schedule):
        if not isinstance(stage, (list, tuple)) or len(stage) != 2:
            raise ValueError("each rate_schedule stage must be (months, rate)")
        stage_months, rate = stage
        _check_rate("rate", rate)
        is_last = index == len(rate_schedule) - 1
        if stage_months is None and is_last:
            stage_months = max(months - len(rates), 0)
        else:
            _check_months("stage months", stage_months)
        rates.extend([rate] * stage_months)
    # The last rate continues until the end of the loan term.
    rates.extend([rate_schedule[-1][1]] * (months - len(rates)))
    return rates[:months]


def build_repayment_schedule(
    principal: int,
    rate_schedule,
    months: int,
    method: str = "annuity",
) -> list[dict]:
    """Return the monthly repayment schedule of a loan.

    rate_schedule: [(months, annual_rate), ...], e.g. [(12, 0.065), (None, 0.10)].
    The last rate continues until the end of the term.
    method: "annuity" (equal instalments, recalculated on the remaining balance
    and remaining months whenever the rate changes) or "declining" (equal
    principal each month plus interest on the remaining balance).
    The last month pays off any rounding difference, so the balance ends at 0.
    """
    _check_whole_vnd("principal", principal)
    _check_months("months", months)
    if method not in REPAYMENT_METHODS:
        raise ValueError(f"method must be one of {REPAYMENT_METHODS}")
    rates = _monthly_rates(rate_schedule, months)

    balance = principal
    fixed_principal = _round_vnd(Decimal(principal) / months)
    instalment = 0
    schedule = []
    for month in range(1, months + 1):
        annual_rate = rates[month - 1]
        interest = _round_vnd(Decimal(balance) * Decimal(str(annual_rate)) / 12)
        if method == "annuity":
            if month == 1 or annual_rate != rates[month - 2]:
                instalment = monthly_payment(balance, annual_rate, months - month + 1)
            principal_paid = instalment - interest
        else:
            principal_paid = fixed_principal
        if month == months:
            principal_paid = balance
        principal_paid = max(0, min(principal_paid, balance))
        balance -= principal_paid
        schedule.append(
            {
                "month": month,
                "annual_rate": annual_rate,
                "payment": principal_paid + interest,
                "interest": interest,
                "principal": principal_paid,
                "balance": balance,
            }
        )
    return schedule


def simulate_home_purchase(
    house_price: int,
    monthly_income: int,
    monthly_expense: int,
    initial_savings: int,
    *,
    down_payment_ratio: float,
    loan_term_months: int,
    rate_schedule,
    repayment_method: str = "annuity",
    max_dti: float = 0.43,
    min_monthly_buffer: int = 0,
    max_months: int = 600,
    transaction_fee: int = 0,
    annual_savings_rate: float = 0.0,
    annual_salary_growth: float = 0.0,
    annual_house_price_growth: float = 0.0,
) -> dict:
    """Return three milestones: cash purchase, down payment, affordable loan.

    - cash: savings >= house price + fee (same as simulate_cash_purchase).
    - down_payment: savings >= down payment + fee.
    - affordable_loan: down payment reached AND the highest monthly repayment
      over the whole loan (including after a promotional rate ends) is at most
      max_dti x income of that month, AND income - expense - repayment
      >= min_monthly_buffer. Future salary rises are not counted.
      Status "cash_first" means cash purchase became possible before any loan
      was affordable.
    """
    if isinstance(down_payment_ratio, bool) or not isinstance(down_payment_ratio, (int, float)):
        raise TypeError("down_payment_ratio must be a number")
    if not isfinite(down_payment_ratio) or not 0 < down_payment_ratio <= 1:
        raise ValueError("down_payment_ratio must be in (0, 1]")
    _check_months("loan_term_months", loan_term_months)
    if repayment_method not in REPAYMENT_METHODS:
        raise ValueError(f"repayment_method must be one of {REPAYMENT_METHODS}")
    if isinstance(max_dti, bool) or not isinstance(max_dti, (int, float)):
        raise TypeError("max_dti must be a number")
    if not isfinite(max_dti) or not 0 < max_dti <= 1:
        raise ValueError("max_dti must be in (0, 1]")
    _check_whole_vnd("min_monthly_buffer", min_monthly_buffer)
    _monthly_rates(rate_schedule, loan_term_months)  # validate early

    cash = simulate_cash_purchase(
        house_price,
        monthly_income,
        monthly_expense,
        initial_savings,
        max_months,
        transaction_fee,
        annual_savings_rate,
        annual_salary_growth,
        annual_house_price_growth,
    )
    history = cash["history"]
    ratio = Decimal(str(down_payment_ratio))

    down_payment_month = None
    loan = None
    for row in history:
        price = row["house_price"]
        down_payment = _round_vnd(Decimal(price) * ratio)
        if row["savings"] < down_payment + transaction_fee:
            continue
        if down_payment_month is None:
            down_payment_month = row["month"]
        income = monthly_income if row["month"] == 0 else row["income"]
        loan_amount = price - down_payment
        schedule = build_repayment_schedule(
            loan_amount, rate_schedule, loan_term_months, repayment_method
        )
        max_payment = max(item["payment"] for item in schedule)
        if income == 0:
            dti = 0.0 if max_payment == 0 else float("inf")
        else:
            dti = max_payment / income
        buffer = income - monthly_expense - max_payment
        if dti <= max_dti and buffer >= min_monthly_buffer:
            loan = {
                "month": row["month"],
                "house_price": price,
                "down_payment": down_payment,
                "transaction_fee": transaction_fee,
                "loan_amount": loan_amount,
                "income": income,
                "first_payment": schedule[0]["payment"],
                "max_payment": max_payment,
                "dti": dti,
                "monthly_buffer": buffer,
                "total_interest": sum(item["interest"] for item in schedule),
                "schedule": schedule,
            }
            break

    cash_month = cash["months_to_buy"]
    if loan is not None:
        loan_status = "reached"
    elif cash_month is not None:
        loan_status = "cash_first"
    else:
        loan_status = "not_reached"

    def milestone(month):
        return {"status": "reached" if month is not None else "not_reached", "month": month}

    return {
        "milestones": {
            "cash": milestone(cash_month),
            "down_payment": milestone(down_payment_month),
            "affordable_loan": {
                "status": loan_status,
                "month": loan["month"] if loan else None,
            },
        },
        "loan": loan,
        "history": history,
    }
