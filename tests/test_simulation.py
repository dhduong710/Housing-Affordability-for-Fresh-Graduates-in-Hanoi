"""Tests for the fixed-cash-flow home purchase simulation."""

import unittest

from src.simulation.financial_simulator import (
    calculate_months_to_buy,
    simulate_cash_purchase,
)

# A price no test can reach, used when only the monthly history matters.
UNREACHABLE = 10**15


class CalculateMonthsToBuyTests(unittest.TestCase):
    def test_reaches_target_after_ten_months(self):
        result = calculate_months_to_buy(
            house_price=200_000_000,
            monthly_income=15_000_000,
            monthly_expense=5_000_000,
            initial_savings=100_000_000,
        )
        self.assertEqual(result, 10)

    def test_already_affordable_at_month_zero(self):
        result = calculate_months_to_buy(200, 5, 10, 200)
        self.assertEqual(result, 0)

    def test_reaches_target_on_last_month(self):
        result = calculate_months_to_buy(200, 15, 5, 100, max_months=10)
        self.assertEqual(result, 10)

    def test_returns_none_when_horizon_is_too_short(self):
        result = calculate_months_to_buy(200, 15, 5, 100, max_months=9)
        self.assertIsNone(result)

    def test_income_not_greater_than_expenses(self):
        for income in (5, 4):
            with self.subTest(income=income):
                result = calculate_months_to_buy(200, income, 5, 100)
                self.assertIsNone(result)

    def test_invalid_values_raise_error(self):
        invalid_inputs = (
            (0, 15, 5, 100, 10),
            (200, -1, 5, 100, 10),
            (200, 15, -1, 100, 10),
            (200, 15, 5, -1, 10),
            (200, 15, 5, 100, 0),
        )
        for arguments in invalid_inputs:
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                calculate_months_to_buy(*arguments)

    def test_invalid_types_raise_error(self):
        invalid_inputs = (
            (200, 15, 5, 100, 1.5),
            (200, 15.5, 5, 100, 10),
            (200, True, 5, 100, 10),
        )
        for arguments in invalid_inputs:
            with self.subTest(arguments=arguments), self.assertRaises(TypeError):
                calculate_months_to_buy(*arguments)


class SimulateCashPurchaseTests(unittest.TestCase):
    def test_savings_interest_is_added_monthly(self):
        result = simulate_cash_purchase(
            UNREACHABLE, 100, 0, 1200, max_months=1, annual_savings_rate=0.12
        )
        month_1 = result["history"][1]
        self.assertEqual(month_1["interest"], 12)
        self.assertEqual(month_1["savings"], 1312)

    def test_no_interest_on_negative_balance(self):
        result = simulate_cash_purchase(
            UNREACHABLE, 5, 10, 0, max_months=3, annual_savings_rate=0.12
        )
        history = result["history"]
        self.assertEqual([row["savings"] for row in history], [0, -5, -10, -15])
        self.assertEqual([row["interest"] for row in history], [0, 0, 0, 0])

    def test_interest_rounds_half_up(self):
        # 50 VND at 1% per month = 0.5 VND, rounded half up to 1.
        result = simulate_cash_purchase(
            UNREACHABLE, 0, 0, 50, max_months=1, annual_savings_rate=0.12
        )
        self.assertEqual(result["history"][1]["interest"], 1)

    def test_transaction_fee_delays_purchase(self):
        self.assertEqual(calculate_months_to_buy(200, 15, 5, 100, transaction_fee=20), 12)
        self.assertIsNone(
            calculate_months_to_buy(200, 15, 5, 100, max_months=11, transaction_fee=20)
        )

    def test_target_price_includes_fee(self):
        result = simulate_cash_purchase(200, 15, 5, 100, transaction_fee=7)
        self.assertEqual(result["history"][0]["target_price"], 207)
        self.assertEqual(result["months_to_buy"], 11)

    def test_reserve_delays_cash_purchase_until_month_34(self):
        arguments = {
            "house_price": 3_000_000_000, "monthly_income": 25_000_000,
            "monthly_expense": 10_000_000, "initial_savings": 3_015_000_000,
            "transaction_fee": 15_000_000, "reserve": 500_000_000,
        }
        result = simulate_cash_purchase(**arguments)
        self.assertEqual(result["months_to_buy"], 34)
        self.assertEqual(calculate_months_to_buy(**arguments), 34)
        self.assertTrue(all(row["savings"] < row["target_price"] for row in result["history"][:-1]))
        last = result["history"][-1]
        self.assertEqual(last["target_price"], 3_515_000_000)
        self.assertEqual(last["savings"] - last["house_price"] - last["transaction_fee"], 510_000_000)

    def test_reserve_stays_in_the_interest_earning_balance(self):
        result = simulate_cash_purchase(
            3_000_000_000, 0, 0, 3_015_000_000, max_months=1,
            transaction_fee=15_000_000, reserve=500_000_000, annual_savings_rate=0.12,
        )
        self.assertIsNone(result["months_to_buy"])
        self.assertEqual(result["history"][1]["interest"], 30_150_000)
        self.assertEqual(result["history"][1]["savings"], 3_045_150_000)

    def test_reserve_is_added_after_the_purchase_month_fee(self):
        result = simulate_cash_purchase(
            4_000_000_000, 0, 0, 0, max_months=12, annual_house_price_growth=1.0,
            transaction_fee_rate=0.005, reserve=500_000_000,
        )
        self.assertEqual(result["history"][0]["target_price"], 4_520_000_000)
        self.assertEqual(result["history"][12]["transaction_fee"], 40_000_000)
        self.assertEqual(result["history"][12]["target_price"], 8_540_000_000)

    def test_zero_reserve_matches_the_default(self):
        for simulate in (simulate_cash_purchase, calculate_months_to_buy):
            with self.subTest(function=simulate.__name__):
                self.assertEqual(
                    simulate(200, 15, 5, 100, transaction_fee=7),
                    simulate(200, 15, 5, 100, transaction_fee=7, reserve=0),
                )

    def test_invalid_reserve_raises_error(self):
        for simulate in (simulate_cash_purchase, calculate_months_to_buy):
            for value, error in ((-1, ValueError), (1.5, TypeError), (True, TypeError), ("500", TypeError)):
                with self.subTest(function=simulate.__name__, reserve=value), self.assertRaises(error):
                    simulate(200, 15, 5, 100, reserve=value)

    def test_salary_grows_after_twelve_months(self):
        result = simulate_cash_purchase(
            UNREACHABLE, 100, 0, 0, max_months=13, annual_salary_growth=0.10
        )
        history = result["history"]
        self.assertEqual(history[12]["income"], 100)
        self.assertEqual(history[13]["income"], 110)

    def test_expenses_grow_after_twelve_months(self):
        # Team plan F07: E0 = 10m, 3%/year -> month 12 = 10m, month 13 = 10.3m.
        result = simulate_cash_purchase(
            UNREACHABLE, 0, 10_000_000, 10**12, max_months=25, annual_expense_growth=0.03
        )
        history = result["history"]
        self.assertEqual(history[0]["expense"], 0)
        self.assertEqual(history[1]["expense"], 10_000_000)
        self.assertEqual(history[12]["expense"], 10_000_000)
        self.assertEqual(history[13]["expense"], 10_300_000)
        self.assertEqual(history[25]["expense"], 10_609_000)

    def test_zero_expense_growth_matches_old_rule(self):
        arguments = {"max_months": 120, "annual_salary_growth": 0.07, "annual_savings_rate": 0.06}
        old = simulate_cash_purchase(900_000_000, 20_000_000, 8_000_000, 50_000_000, **arguments)
        new = simulate_cash_purchase(
            900_000_000, 20_000_000, 8_000_000, 50_000_000, annual_expense_growth=0.0, **arguments
        )
        self.assertEqual(old, new)
        self.assertTrue(all(row["expense"] == 8_000_000 for row in new["history"][1:]))

    def test_expense_growth_delays_purchase(self):
        flat = calculate_months_to_buy(300_000_000, 15_000_000, 5_000_000, 100_000_000)
        rising = calculate_months_to_buy(
            300_000_000, 15_000_000, 5_000_000, 100_000_000, annual_expense_growth=0.5
        )
        self.assertEqual(flat, 20)
        self.assertGreater(rising, flat)

    def test_fee_follows_the_price_of_each_month(self):
        # Team plan F08: f = 0.5%; price 4 bn -> fee 20m, price 8 bn -> fee 40m.
        result = simulate_cash_purchase(
            4_000_000_000, 0, 0, 0, max_months=12, annual_house_price_growth=1.0,
            transaction_fee_rate=0.005,
        )
        history = result["history"]
        self.assertEqual(history[0]["transaction_fee"], 20_000_000)
        self.assertEqual(history[12]["house_price"], 8_000_000_000)
        self.assertEqual(history[12]["transaction_fee"], 40_000_000)
        self.assertEqual(history[12]["target_price"], 8_040_000_000)

    def test_fee_rate_without_price_growth_matches_fixed_fee(self):
        fixed = simulate_cash_purchase(3_000_000_000, 50_000_000, 15_000_000, 200_000_000,
                                       transaction_fee=15_000_000)
        rate = simulate_cash_purchase(3_000_000_000, 50_000_000, 15_000_000, 200_000_000,
                                      transaction_fee_rate=0.005)
        self.assertEqual(fixed, rate)

    def test_fixed_fee_and_fee_rate_are_not_added_together(self):
        with self.assertRaises(ValueError):
            simulate_cash_purchase(200, 15, 5, 100, transaction_fee=1, transaction_fee_rate=0.01)
        with self.assertRaises(ValueError):
            simulate_cash_purchase(200, 15, 5, 100, transaction_fee_rate=1.0)

    def test_deficit_stays_negative(self):
        # Team plan F09: expenses above income make savings negative; the deficit is
        # kept (no consumer-loan interest) and is never counted as savings.
        result = simulate_cash_purchase(
            UNREACHABLE, 10, 15, 12, max_months=4, annual_savings_rate=0.12
        )
        self.assertEqual([row["savings"] for row in result["history"]], [12, 7, 2, -3, -8])
        self.assertIsNone(result["months_to_buy"])

    def test_house_price_compounds_monthly(self):
        result = simulate_cash_purchase(
            1200, 0, 0, 0, max_months=24, annual_house_price_growth=0.21
        )
        history = result["history"]
        self.assertEqual(history[0]["house_price"], 1200)
        self.assertEqual(history[12]["house_price"], 1452)
        self.assertEqual(history[24]["house_price"], 1757)

    def test_house_price_outruns_savings(self):
        result = calculate_months_to_buy(
            1_000_000_000,
            15_000_000,
            5_000_000,
            0,
            annual_house_price_growth=0.30,
        )
        self.assertIsNone(result)

    def test_history_length(self):
        bought = simulate_cash_purchase(200, 15, 5, 100)
        self.assertEqual(len(bought["history"]), bought["months_to_buy"] + 1)
        not_bought = simulate_cash_purchase(200, 15, 5, 100, max_months=9)
        self.assertIsNone(not_bought["months_to_buy"])
        self.assertEqual(len(not_bought["history"]), 10)

    def test_month_zero_row(self):
        result = simulate_cash_purchase(
            UNREACHABLE, 15, 5, 100, max_months=1, annual_savings_rate=0.12
        )
        month_0 = result["history"][0]
        self.assertEqual(month_0["month"], 0)
        self.assertEqual(month_0["income"], 0)
        self.assertEqual(month_0["expense"], 0)
        self.assertEqual(month_0["interest"], 0)
        self.assertEqual(month_0["savings"], 100)

    def test_invalid_rates_raise_error(self):
        rate_names = (
            "annual_savings_rate",
            "annual_salary_growth",
            "annual_house_price_growth",
            "annual_expense_growth",
            "transaction_fee_rate",
        )
        for name in rate_names:
            for value in (-0.01, float("nan"), float("inf")):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    simulate_cash_purchase(200, 15, 5, 100, **{name: value})
            for value in (True, "0.05"):
                with self.subTest(name=name, value=value), self.assertRaises(TypeError):
                    simulate_cash_purchase(200, 15, 5, 100, **{name: value})

    def test_invalid_fee_raises_error(self):
        with self.assertRaises(ValueError):
            simulate_cash_purchase(200, 15, 5, 100, transaction_fee=-1)
        with self.assertRaises(TypeError):
            simulate_cash_purchase(200, 15, 5, 100, transaction_fee=1.5)

    def test_realistic_example(self):
        result = calculate_months_to_buy(
            house_price=300_000_000,
            monthly_income=15_000_000,
            monthly_expense=5_000_000,
            initial_savings=100_000_000,
        )
        self.assertEqual(result, 20)

    def test_calculate_matches_simulate(self):
        cases = (
            {"house_price": 200, "monthly_income": 15, "monthly_expense": 5, "initial_savings": 100},
            {
                "house_price": 1_000_000,
                "monthly_income": 30_000,
                "monthly_expense": 10_000,
                "initial_savings": 50_000,
                "transaction_fee": 5_000,
                "annual_savings_rate": 0.05,
                "annual_salary_growth": 0.08,
                "annual_house_price_growth": 0.04,
            },
            {"house_price": 200, "monthly_income": 5, "monthly_expense": 5, "initial_savings": 100},
        )
        for kwargs in cases:
            with self.subTest(kwargs=kwargs):
                self.assertEqual(
                    calculate_months_to_buy(**kwargs),
                    simulate_cash_purchase(**kwargs)["months_to_buy"],
                )


if __name__ == "__main__":
    unittest.main()
