"""Tests for the down payment and bank loan simulation."""

import unittest

from src.simulation.financial_simulator import simulate_cash_purchase
from src.simulation.mortgage import (
    build_repayment_schedule,
    monthly_payment,
    simulate_home_purchase,
)

LOAN = 2_100_000_000  # 3 billion VND apartment, 30% down payment
PROMO_THEN_FLOAT = [(12, 0.065), (None, 0.10)]  # 6.5% for 12 months, then 10%


class MonthlyPaymentTests(unittest.TestCase):
    def test_annuity_hand_example(self):
        # 2.1 billion over 20 years at 9%/year: A = L*r / (1 - (1+r)^-n), r = 0.0075
        self.assertEqual(monthly_payment(LOAN, 0.09, 240), 18_894_245)

    def test_zero_rate_divides_principal_evenly(self):
        self.assertEqual(monthly_payment(1_200_000, 0, 12), 100_000)

    def test_single_month_pays_principal_plus_one_month_interest(self):
        self.assertEqual(monthly_payment(1_000_000, 0.12, 1), 1_010_000)

    def test_invalid_values_raise_error(self):
        for args in ((-1, 0.09, 12), (LOAN, -0.01, 12), (LOAN, 0.09, 0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                monthly_payment(*args)
        for args in ((1.5, 0.09, 12), (LOAN, 0.09, 1.5), (LOAN, True, 12)):
            with self.subTest(args=args), self.assertRaises(TypeError):
                monthly_payment(*args)


class RepaymentScheduleTests(unittest.TestCase):
    def test_annuity_schedule_pays_off_loan(self):
        schedule = build_repayment_schedule(LOAN, [(1, 0.09)], 240)
        self.assertEqual(len(schedule), 240)
        self.assertEqual(schedule[0]["payment"], 18_894_245)
        self.assertEqual(schedule[-1]["balance"], 0)
        self.assertEqual(sum(row["principal"] for row in schedule), LOAN)

    def test_declining_balance_schedule(self):
        schedule = build_repayment_schedule(LOAN, [(1, 0.09)], 240, method="declining")
        # Principal 8,750,000 each month; first interest 2.1bn x 0.75% = 15,750,000.
        self.assertEqual(schedule[0]["payment"], 24_500_000)
        self.assertEqual(schedule[-1]["payment"], 8_815_625)
        self.assertTrue(all(row["principal"] == 8_750_000 for row in schedule))
        self.assertEqual(schedule[-1]["balance"], 0)

    def test_annuity_recalculated_when_promotion_ends(self):
        schedule = build_repayment_schedule(LOAN, PROMO_THEN_FLOAT, 240)
        self.assertEqual(schedule[0]["payment"], 15_657_036)
        self.assertEqual(schedule[11]["payment"], 15_657_036)
        self.assertEqual(schedule[12]["annual_rate"], 0.10)
        self.assertEqual(schedule[12]["payment"], 20_086_927)
        self.assertEqual(schedule[-1]["balance"], 0)

    def test_declining_balance_with_promotion(self):
        schedule = build_repayment_schedule(LOAN, PROMO_THEN_FLOAT, 240, method="declining")
        self.assertEqual(schedule[0]["payment"], 20_125_000)
        # Month 13: balance 1.995bn x 10%/12 = 16,625,000 interest + 8,750,000 principal.
        self.assertEqual(schedule[12]["payment"], 25_375_000)

    def test_last_rate_continues_to_end_of_term(self):
        schedule = build_repayment_schedule(LOAN, [(12, 0.065)], 240)
        self.assertEqual(schedule[100]["annual_rate"], 0.065)
        self.assertEqual(schedule[-1]["balance"], 0)

    def test_zero_principal_gives_zero_payments(self):
        schedule = build_repayment_schedule(0, [(1, 0.09)], 12)
        self.assertTrue(all(row["payment"] == 0 for row in schedule))

    def test_invalid_schedule_raises_error(self):
        for rates in ([], [(0, 0.09)], [(12, -0.01)], [(12, 0.09, 1)]):
            with self.subTest(rates=rates), self.assertRaises(ValueError):
                build_repayment_schedule(LOAN, rates, 240)
        with self.assertRaises(ValueError):
            build_repayment_schedule(LOAN, [(1, 0.09)], 240, method="flat")


class SimulateHomePurchaseTests(unittest.TestCase):
    """Hand-worked examples with a fixed down payment (always ratio x price)."""

    def simulate(self, **overrides):
        arguments = {
            "down_payment_mode": "fixed",
            "house_price": 3_000_000_000,
            "monthly_income": 50_000_000,
            "monthly_expense": 15_000_000,
            "initial_savings": 200_000_000,
            "down_payment_ratio": 0.3,
            "loan_term_months": 240,
            "rate_schedule": PROMO_THEN_FLOAT,
            "annual_savings_rate": 0.05,
            "annual_salary_growth": 0.07,
            "annual_house_price_growth": 0.05,
        }
        arguments.update(overrides)
        return simulate_home_purchase(**arguments)

    def test_three_milestones_example(self):
        result = self.simulate()
        milestones = result["milestones"]
        self.assertEqual(milestones["cash"], {"status": "reached", "month": 74})
        self.assertEqual(milestones["down_payment"], {"status": "reached", "month": 21})
        self.assertEqual(milestones["affordable_loan"], {"status": "reached", "month": 21})
        loan = result["loan"]
        self.assertEqual(loan["loan_amount"], 2_287_181_177)
        self.assertEqual(loan["max_payment"], 21_877_385)
        self.assertAlmostEqual(loan["dti"], 0.4089, places=4)

    def test_down_payment_reached_but_loan_never_affordable(self):
        result = self.simulate(
            monthly_income=25_000_000, monthly_expense=10_000_000, initial_savings=100_000_000
        )
        milestones = result["milestones"]
        self.assertEqual(milestones["down_payment"]["month"], 50)
        self.assertEqual(milestones["cash"]["month"], 147)
        self.assertEqual(milestones["affordable_loan"], {"status": "cash_first", "month": None})
        self.assertIsNone(result["loan"])

    def test_affordable_during_promotion_but_not_after(self):
        fixed_promo = {
            "monthly_income": 40_000_000,
            "monthly_expense": 10_000_000,
            "initial_savings": 1_000_000_000,
            "annual_savings_rate": 0.0,
            "annual_salary_growth": 0.0,
            "annual_house_price_growth": 0.0,
        }
        # 6.5% for the whole loan: 15.66m / 40m = 39% DTI, affordable at month 0.
        cheap = self.simulate(rate_schedule=[(1, 0.065)], **fixed_promo)
        self.assertEqual(cheap["milestones"]["affordable_loan"]["month"], 0)
        # 10% after 12 months: 20.09m / 40m = 50% DTI, never affordable.
        reset = self.simulate(**fixed_promo)
        self.assertEqual(reset["milestones"]["down_payment"]["month"], 0)
        self.assertEqual(reset["milestones"]["affordable_loan"]["status"], "cash_first")

    def test_minimum_buffer_blocks_tight_budget(self):
        common = {
            "monthly_income": 40_000_000,
            "monthly_expense": 10_000_000,
            "initial_savings": 1_000_000_000,
            "rate_schedule": [(1, 0.065)],
            "annual_savings_rate": 0.0,
            "annual_salary_growth": 0.0,
            "annual_house_price_growth": 0.0,
        }
        # 40m - 10m - 15.66m = 14.34m left each month.
        self.assertEqual(self.simulate(min_monthly_buffer=14_000_000, **common)["loan"]["month"], 0)
        blocked = self.simulate(min_monthly_buffer=20_000_000, **common)
        self.assertNotEqual(blocked["milestones"]["affordable_loan"]["month"], 0)

    def test_declining_method_needs_more_income_than_annuity(self):
        annuity = self.simulate()["milestones"]["affordable_loan"]["month"]
        declining = self.simulate(repayment_method="declining")["milestones"]["affordable_loan"]
        self.assertEqual(declining["status"], "cash_first")
        self.assertIsNone(declining["month"])
        self.assertEqual(annuity, 21)

    def test_full_down_payment_needs_no_loan(self):
        # 100% down payment: the loan is 0, so this is a cash purchase (no schedule).
        result = self.simulate(down_payment_ratio=1.0)
        milestones = result["milestones"]
        self.assertIsNone(result["loan"])
        self.assertEqual(milestones["affordable_loan"], {"status": "cash_first", "month": None})
        self.assertEqual(milestones["down_payment"]["month"], milestones["cash"]["month"])

    def test_not_reached_within_horizon(self):
        result = self.simulate(
            monthly_income=20_000_000, monthly_expense=19_000_000, initial_savings=0, max_months=24
        )
        for name in ("cash", "down_payment", "affordable_loan"):
            self.assertEqual(result["milestones"][name], {"status": "not_reached", "month": None})

    def test_history_matches_cash_simulation(self):
        result = self.simulate()
        cash = simulate_cash_purchase(
            3_000_000_000, 50_000_000, 15_000_000, 200_000_000, 600, 0, 0.05, 0.07, 0.05
        )
        self.assertEqual(result["history"], cash["history"])

    def test_invalid_inputs_raise_error(self):
        for overrides in (
            {"down_payment_ratio": 0},
            {"down_payment_ratio": 1.5},
            {"loan_term_months": 0},
            {"max_dti": 0},
            {"max_dti": 1.2},
            {"repayment_method": "flat"},
            {"min_monthly_buffer": -1},
            {"rate_schedule": []},
            {"down_payment_mode": "all"},
            {"reserve": -1},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.simulate(**overrides)
        for overrides in (
            {"down_payment_ratio": True},
            {"loan_term_months": 1.5},
            {"reserve": 1.5},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(TypeError):
                self.simulate(**overrides)



class MinimumDownPaymentTests(unittest.TestCase):
    """Default mode: down_payment_ratio is a minimum; available savings all go in.

    Cases from the team leader's M6 action plan (F01, F02).
    """

    FLAT_10 = ((None, 0.10),)

    def simulate(self, **overrides):
        arguments = {
            "house_price": 3_000_000_000,
            "monthly_income": 25_000_000,
            "monthly_expense": 10_000_000,
            "initial_savings": 2_700_000_000,
            "down_payment_ratio": 0.3,
            "loan_term_months": 300,
            "rate_schedule": self.FLAT_10,
            "max_dti": 0.43,
        }
        arguments.update(overrides)
        return simulate_home_purchase(**arguments)

    def test_savings_above_minimum_reduce_the_loan(self):
        # 2.7 bn of 3 bn saved: borrow 300m (2.73m/month), affordable now.
        result = self.simulate()
        loan = result["loan"]
        self.assertEqual(result["milestones"]["affordable_loan"], {"status": "reached", "month": 0})
        self.assertEqual(loan["down_payment"], 2_700_000_000)
        self.assertEqual(loan["minimum_down_payment"], 900_000_000)
        self.assertEqual(loan["loan_amount"], 300_000_000)
        self.assertEqual(loan["first_payment"], monthly_payment(300_000_000, 0.10, 300))
        self.assertEqual(loan["first_payment"], 2_726_102)
        # The last month also pays the rounding difference, so it is slightly higher.
        self.assertLess(loan["max_payment"] - loan["first_payment"], 1_000)
        # The old fixed rule borrows 2.1 bn (19.08m/month > 43% of 25m): no loan.
        fixed = self.simulate(down_payment_mode="fixed")
        self.assertEqual(monthly_payment(2_100_000_000, 0.10, 300), 19_082_716)
        self.assertIsNone(fixed["loan"])
        self.assertEqual(fixed["milestones"]["affordable_loan"]["status"], "cash_first")

    def test_ninety_percent_saved_borrows_ten_percent(self):
        loan = self.simulate()["loan"]
        self.assertEqual(loan["loan_amount"], loan["house_price"] // 10)

    def test_enough_for_full_price_buys_outright(self):
        # F02: price 3 bn, savings 3 bn, 100% minimum, no fee or reserve.
        result = self.simulate(initial_savings=3_000_000_000, down_payment_ratio=1.0)
        milestones = result["milestones"]
        self.assertEqual(milestones["cash"], {"status": "reached", "month": 0})
        self.assertEqual(milestones["down_payment"], {"status": "reached", "month": 0})
        self.assertEqual(milestones["affordable_loan"], {"status": "cash_first", "month": None})
        self.assertIsNone(result["loan"])
        self.assertEqual(len(result["history"]), 1)  # month 0 only

    def test_cash_wins_in_the_same_month(self):
        # Enough for price + fee: buy outright even though a tiny loan would pass.
        result = self.simulate(initial_savings=3_015_000_000, transaction_fee=15_000_000)
        self.assertIsNone(result["loan"])
        self.assertEqual(result["milestones"]["cash"]["month"], 0)
        self.assertEqual(result["milestones"]["affordable_loan"]["status"], "cash_first")

    def test_fee_and_reserve_are_kept_out_of_the_down_payment(self):
        result = self.simulate(transaction_fee=15_000_000, reserve=100_000_000)
        loan = result["loan"]
        self.assertEqual(loan["available_funds"], 2_700_000_000 - 15_000_000 - 100_000_000)
        self.assertEqual(loan["down_payment"], loan["available_funds"])
        self.assertEqual(loan["loan_amount"], 415_000_000)

    def test_reserve_delays_the_down_payment(self):
        # 900m minimum: 1 bn saved is enough, but not when 200m must stay in reserve.
        common = {"initial_savings": 1_000_000_000, "monthly_income": 100_000_000}
        self.assertEqual(self.simulate(**common)["milestones"]["down_payment"]["month"], 0)
        later = self.simulate(reserve=200_000_000, **common)["milestones"]["down_payment"]
        self.assertGreater(later["month"], 0)

    def test_cash_reserve_delays_full_down_payment_until_month_34(self):
        # 500m still needed / 15m saved each month -> first cash month is 34.
        for mode in ("minimum", "fixed"):
            for horizon, month in ((33, None), (34, 34)):
                with self.subTest(mode=mode, horizon=horizon):
                    result = self.simulate(
                        initial_savings=3_015_000_000, transaction_fee=15_000_000,
                        reserve=500_000_000, down_payment_ratio=1.0,
                        down_payment_mode=mode, max_months=horizon,
                    )
                    milestones = result["milestones"]
                    self.assertEqual(milestones["cash"]["month"], month)
                    self.assertEqual(milestones["down_payment"]["month"], month)
                    status = "cash_first" if month is not None else "not_reached"
                    self.assertEqual(milestones["affordable_loan"]["status"], status)
                    self.assertIsNone(result["loan"])
                    self.assertEqual(len(result["history"]), horizon + 1)
                    if month is not None:
                        row = result["history"][-1]
                        self.assertEqual(
                            row["savings"] - row["house_price"] - row["transaction_fee"],
                            510_000_000,
                        )

    def test_reserve_allows_a_real_loan_before_cash(self):
        # Savings cover price + fee, but keeping 500m requires borrowing 500m.
        result = self.simulate(
            initial_savings=3_015_000_000, transaction_fee=15_000_000,
            reserve=500_000_000, max_months=30,
        )
        self.assertEqual(result["milestones"]["cash"]["status"], "not_reached")
        self.assertEqual(result["milestones"]["affordable_loan"], {"status": "reached", "month": 0})
        self.assertEqual(result["loan"]["loan_amount"], 500_000_000)

    def test_cash_at_month_zero_keeps_the_exact_reserve(self):
        for mode in ("minimum", "fixed"):
            with self.subTest(mode=mode):
                result = self.simulate(
                    initial_savings=3_515_000_000, transaction_fee_rate=0.005,
                    reserve=500_000_000, down_payment_mode=mode,
                )
                self.assertEqual(result["milestones"]["cash"]["month"], 0)
                self.assertEqual(result["milestones"]["affordable_loan"]["status"], "cash_first")
                self.assertIsNone(result["loan"])
                row = result["history"][0]
                self.assertEqual(
                    row["savings"] - row["house_price"] - row["transaction_fee"],
                    500_000_000,
                )

    def test_minimum_mode_never_later_than_fixed(self):
        for savings in (200_000_000, 900_000_000, 1_500_000_000, 2_700_000_000):
            minimum = self.simulate(initial_savings=savings)["milestones"]
            fixed = self.simulate(initial_savings=savings, down_payment_mode="fixed")["milestones"]
            with self.subTest(savings=savings):
                self.assertEqual(minimum["down_payment"], fixed["down_payment"])
                self.assertEqual(minimum["cash"], fixed["cash"])
                if fixed["affordable_loan"]["month"] is not None:
                    self.assertLessEqual(
                        minimum["affordable_loan"]["month"], fixed["affordable_loan"]["month"]
                    )


class GrowingCostsTests(unittest.TestCase):
    """Team plan F07/F08: expenses grow yearly, the fee follows the price."""

    def simulate(self, **overrides):
        arguments = {
            "house_price": 3_000_000_000,
            "monthly_income": 40_000_000,
            "monthly_expense": 10_000_000,
            "initial_savings": 200_000_000,
            "down_payment_ratio": 0.3,
            "loan_term_months": 300,
            "rate_schedule": [(None, 0.10)],
            "max_dti": 0.5,
            "annual_salary_growth": 0.05,
            "annual_house_price_growth": 0.05,
            "annual_expense_growth": 0.04,
            "transaction_fee_rate": 0.005,
        }
        arguments.update(overrides)
        return simulate_home_purchase(**arguments)

    def test_loan_uses_costs_of_the_purchase_month(self):
        result = self.simulate()
        loan = result["loan"]
        row = result["history"][loan["month"]]
        self.assertGreater(loan["month"], 12)
        self.assertEqual(loan["expense"], row["expense"])
        self.assertGreater(loan["expense"], 10_000_000)
        self.assertEqual(loan["transaction_fee"], row["transaction_fee"])
        self.assertEqual(loan["transaction_fee"], round(row["house_price"] * 0.005))
        self.assertEqual(loan["monthly_buffer"], loan["income"] - loan["expense"] - loan["max_payment"])
        self.assertEqual(loan["down_payment"], row["savings"] - row["transaction_fee"])

    def test_buffer_checked_with_grown_expenses(self):
        # Buffer 12.5m. Flat expenses: month 27 passes (44.1 - 10 - 21.07 = 13.03m).
        # With 4%/year, month 27 expenses are 10.82m, leaving 12.15m: too little,
        # so the loan passes only at month 29 (smaller loan, 12.50m left).
        flat = self.simulate(annual_expense_growth=0.0, min_monthly_buffer=12_500_000)
        rising = self.simulate(annual_expense_growth=0.04, min_monthly_buffer=12_500_000)
        self.assertEqual(flat["loan"]["month"], 27)
        self.assertEqual(flat["loan"]["monthly_buffer"], 13_031_097)
        self.assertEqual(rising["history"][27]["expense"], 10_816_000)
        self.assertEqual(rising["loan"]["month"], 29)
        self.assertEqual(rising["loan"]["expense"], 10_816_000)
        self.assertGreaterEqual(rising["loan"]["monthly_buffer"], 12_500_000)

    def test_month_zero_uses_starting_expense(self):
        result = self.simulate(initial_savings=2_700_000_000)
        self.assertEqual(result["loan"]["month"], 0)
        self.assertEqual(result["loan"]["expense"], 10_000_000)


if __name__ == "__main__":
    unittest.main()
