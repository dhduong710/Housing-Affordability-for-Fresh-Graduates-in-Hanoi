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
    def simulate(self, **overrides):
        arguments = dict(
            house_price=3_000_000_000,
            monthly_income=50_000_000,
            monthly_expense=15_000_000,
            initial_savings=200_000_000,
            down_payment_ratio=0.3,
            loan_term_months=240,
            rate_schedule=PROMO_THEN_FLOAT,
            annual_savings_rate=0.05,
            annual_salary_growth=0.07,
            annual_house_price_growth=0.05,
        )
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
        fixed_promo = dict(
            monthly_income=40_000_000,
            monthly_expense=10_000_000,
            initial_savings=1_000_000_000,
            annual_savings_rate=0.0,
            annual_salary_growth=0.0,
            annual_house_price_growth=0.0,
        )
        # 6.5% for the whole loan: 15.66m / 40m = 39% DTI, affordable at month 0.
        cheap = self.simulate(rate_schedule=[(1, 0.065)], **fixed_promo)
        self.assertEqual(cheap["milestones"]["affordable_loan"]["month"], 0)
        # 10% after 12 months: 20.09m / 40m = 50% DTI, never affordable.
        reset = self.simulate(**fixed_promo)
        self.assertEqual(reset["milestones"]["down_payment"]["month"], 0)
        self.assertEqual(reset["milestones"]["affordable_loan"]["status"], "cash_first")

    def test_minimum_buffer_blocks_tight_budget(self):
        common = dict(
            monthly_income=40_000_000,
            monthly_expense=10_000_000,
            initial_savings=1_000_000_000,
            rate_schedule=[(1, 0.065)],
            annual_savings_rate=0.0,
            annual_salary_growth=0.0,
            annual_house_price_growth=0.0,
        )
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
        result = self.simulate(down_payment_ratio=1.0)
        self.assertEqual(result["loan"]["loan_amount"], 0)
        self.assertEqual(result["loan"]["max_payment"], 0)
        self.assertEqual(result["loan"]["month"], result["milestones"]["cash"]["month"])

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
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.simulate(**overrides)
        for overrides in ({"down_payment_ratio": True}, {"loan_term_months": 1.5}):
            with self.subTest(overrides=overrides), self.assertRaises(TypeError):
                self.simulate(**overrides)


if __name__ == "__main__":
    unittest.main()
