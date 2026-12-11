"""Tests for the three scenarios (conservative / base / optimistic)."""

import csv
import tempfile
import unittest
from pathlib import Path

from src.simulation.mortgage import simulate_home_purchase
from src.simulation.scenarios import (
    COLUMNS,
    PARAMETER_UNITS,
    SCENARIO_IDS,
    load_scenarios,
    rate_schedule,
    run_scenarios,
    scenario_prices,
    summary_rows,
)

# Model output for a 70 m2, 2-bedroom apartment in Ha Dong (src.modeling_v2.predict).
PREDICTION = {
    "price_vnd": 4220589922.0286593,
    "sensitivity_low_vnd": 3412135059.531409,
    "sensitivity_high_vnd": 5320974749.161232,
}
USER = dict(monthly_income=50_000_000, monthly_expense=15_000_000, initial_savings=200_000_000)
SAME_PRICE = {sid: 3_000_000_000 for sid in SCENARIO_IDS}


def write_config(rows):
    """Write a scenario table to a temporary file and return its path."""
    folder = tempfile.mkdtemp()
    path = Path(folder) / "scenarios.csv"
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    return path


def valid_rows():
    """A complete table where every scenario uses the same simple values."""
    values = {
        "annual_salary_growth": "7",
        "annual_house_price_growth": "5",
        "annual_savings_rate": "6",
        "down_payment_ratio": "30",
        "loan_term_months": "240",
        "promo_rate": "6.5",
        "promo_months": "12",
        "post_promo_rate": "10",
        "max_dti": "43",
        "transaction_fee_ratio": "0.5",
    }
    return [
        [sid, name, values[name], unit, "assumed", "test source", ""]
        for sid in SCENARIO_IDS
        for name, unit in PARAMETER_UNITS.items()
    ]


class LoadScenariosTests(unittest.TestCase):
    def test_default_config_has_three_complete_scenarios(self):
        scenarios = load_scenarios()
        self.assertEqual(tuple(scenarios), SCENARIO_IDS)
        for sid, scenario in scenarios.items():
            with self.subTest(scenario=sid):
                self.assertEqual(set(scenario["parameters"]), set(PARAMETER_UNITS))
                for source in scenario["sources"].values():
                    self.assertIn(source["observed/assumed"], ("observed", "assumed"))
                    self.assertTrue(source["source/date"])

    def test_default_values_are_converted(self):
        scenarios = load_scenarios()
        base = scenarios["base"]["parameters"]
        self.assertEqual(base["annual_salary_growth"], 0.07)
        self.assertEqual(base["post_promo_rate"], 0.1075)
        self.assertEqual(base["transaction_fee_ratio"], 0.005)
        self.assertEqual(base["loan_term_months"], 300)
        self.assertIsInstance(base["loan_term_months"], int)
        self.assertEqual(scenarios["conservative"]["parameters"]["max_dti"], 0.36)
        self.assertEqual(scenarios["optimistic"]["parameters"]["max_dti"], 0.5)

    def test_default_scenarios_go_from_cautious_to_optimistic(self):
        p = {sid: s["parameters"] for sid, s in load_scenarios().items()}
        c, b, o = p["conservative"], p["base"], p["optimistic"]
        # Higher is better for the buyer.
        for name in ("annual_salary_growth", "annual_savings_rate", "max_dti"):
            with self.subTest(parameter=name):
                self.assertLessEqual(c[name], b[name])
                self.assertLessEqual(b[name], o[name])
        # Lower is better for the buyer.
        for name in ("annual_house_price_growth", "down_payment_ratio", "post_promo_rate"):
            with self.subTest(parameter=name):
                self.assertGreaterEqual(c[name], b[name])
                self.assertGreaterEqual(b[name], o[name])

    def test_valid_custom_table_loads(self):
        scenarios = load_scenarios(write_config(valid_rows()))
        self.assertEqual(scenarios["base"]["parameters"]["annual_savings_rate"], 0.06)
        self.assertEqual(scenarios["base"]["sources"]["max_dti"]["value"], "43")

    def test_invalid_table_raises_error(self):
        def changed(index, column, value):
            rows = valid_rows()
            rows[index][column] = value
            return rows

        cases = {
            "unknown scenario": changed(0, 0, "pessimistic"),
            "unknown parameter": changed(0, 1, "inflation"),
            "not a number": changed(0, 2, "seven"),
            "negative value": changed(0, 2, "-1"),
            "months not whole": changed(4, 2, "240.5"),
            "wrong unit": changed(0, 3, "fraction"),
            "bad label": changed(0, 4, "guess"),
            "empty source": changed(0, 5, ""),
            "missing parameter": valid_rows()[1:],
            "duplicate parameter": valid_rows() + [valid_rows()[0]],
        }
        for name, rows in cases.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                load_scenarios(write_config(rows))

    def test_missing_column_raises_error(self):
        folder = tempfile.mkdtemp()
        path = Path(folder) / "scenarios.csv"
        path.write_text("scenario_id,parameter,value\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            load_scenarios(path)


class RateScheduleTests(unittest.TestCase):
    def test_promo_then_post_promo_rate(self):
        parameters = {"promo_rate": 0.065, "promo_months": 12, "post_promo_rate": 0.1075}
        self.assertEqual(rate_schedule(parameters), [(12, 0.065), (None, 0.1075)])

    def test_no_promo_uses_post_promo_rate_for_whole_loan(self):
        parameters = {"promo_rate": 0.065, "promo_months": 0, "post_promo_rate": 0.1075}
        self.assertEqual(rate_schedule(parameters), [(1, 0.1075)])


class ScenarioPricesTests(unittest.TestCase):
    def test_model_output_mapped_to_scenarios(self):
        self.assertEqual(
            scenario_prices(PREDICTION),
            {"conservative": 5_320_974_749, "base": 4_220_589_922, "optimistic": 3_412_135_060},
        )

    def test_manual_price_used_for_all_scenarios(self):
        prices = scenario_prices(PREDICTION, manual_price=3_000_000_000)
        self.assertEqual(prices, SAME_PRICE)

    def test_invalid_prices_raise_error(self):
        with self.assertRaises(ValueError):
            scenario_prices()
        for manual in (0, -1):
            with self.subTest(manual=manual), self.assertRaises(ValueError):
                scenario_prices(manual_price=manual)
        for manual in (1.5e9, True):
            with self.subTest(manual=manual), self.assertRaises(TypeError):
                scenario_prices(manual_price=manual)
        for bad in (float("nan"), 0.0):
            with self.subTest(price=bad), self.assertRaises(ValueError):
                scenario_prices(dict(PREDICTION, price_vnd=bad))


class RunScenariosTests(unittest.TestCase):
    def test_same_as_calling_simulator_directly(self):
        results = run_scenarios(SAME_PRICE, **USER)
        direct = simulate_home_purchase(
            3_000_000_000,
            50_000_000,
            15_000_000,
            200_000_000,
            down_payment_ratio=0.3,
            loan_term_months=300,
            rate_schedule=[(12, 0.065), (None, 0.1075)],
            max_dti=0.43,
            transaction_fee_rate=0.005,  # 0.5% of the price in the month of purchase
            annual_savings_rate=0.065,
            annual_salary_growth=0.07,
            annual_house_price_growth=0.05,
        )
        self.assertEqual(results["base"]["result"], direct)

    def test_three_scenarios_example(self):
        # 3 billion VND apartment, income 50m, expense 15m, savings 200m. Default
        # minimum down payment: all savings except the fee go in, loan = price - (S - fee).
        # The fee is 0.5% of the price in the month of purchase.
        results = run_scenarios(SAME_PRICE, **USER)
        rows = {row["scenario_id"]: row for row in summary_rows(results)}
        self.assertEqual([rows[sid]["loan_month"] for sid in SCENARIO_IDS], [60, 21, 12])
        self.assertEqual([rows[sid]["cash_month"] for sid in SCENARIO_IDS], [163, 71, 58])
        self.assertEqual([rows[sid]["down_payment_month"] for sid in SCENARIO_IDS], [35, 21, 12])
        for sid in SCENARIO_IDS:
            loan = results[sid]["result"]["loan"]
            row = results[sid]["result"]["history"][loan["month"]]
            with self.subTest(scenario=sid):
                fee = round(row["house_price"] * 0.005)
                self.assertEqual(loan["transaction_fee"], fee)
                self.assertEqual(loan["loan_amount"], row["house_price"] - (row["savings"] - fee))
        # Month 21: price 3.27 billion, fee 16.3m.
        self.assertEqual(rows["base"]["loan_amount"], 2_251_309_677)
        self.assertEqual(rows["base"]["max_payment"], 21_481_673)
        # Month 12: price 3.06 billion, savings 648.2m - 15.3m fee go in, loan 2.43 billion.
        self.assertEqual(rows["optimistic"]["loan_amount"], 2_427_101_500)

    def test_three_scenarios_example_fixed_down_payment(self):
        # Hand-checked with the first version's rules: down payment fixed at
        # ratio x price and a fixed fee of 0.5% of the starting price (15m).
        first_version = dict(
            down_payment_mode="fixed", transaction_fee=15_000_000, transaction_fee_rate=0
        )
        rows = {
            row["scenario_id"]: row
            for row in summary_rows(run_scenarios(SAME_PRICE, **USER, **first_version))
        }
        conservative, base, optimistic = rows["conservative"], rows["base"], rows["optimistic"]
        self.assertEqual(conservative["cash_month"], 161)
        self.assertEqual(conservative["down_payment_month"], 35)
        self.assertEqual(conservative["loan_status"], "cash_first")
        self.assertEqual(base["cash_month"], 71)
        self.assertEqual(base["loan_month"], 21)
        self.assertEqual(base["loan_amount"], 2_287_181_177)
        self.assertEqual(base["max_payment"], 21_823_817)
        self.assertEqual(optimistic["cash_month"], 58)
        self.assertEqual(optimistic["loan_month"], 12)
        # Month 12: price 3.06 billion, 20% down payment, loan 2.448 billion.
        self.assertEqual(optimistic["loan_amount"], 2_448_000_000)
        self.assertEqual(optimistic["max_payment"], 20_432_282)
        self.assertAlmostEqual(optimistic["dti"], 0.4086, places=4)

    def test_model_prices_example(self):
        rows = summary_rows(run_scenarios(scenario_prices(PREDICTION), **USER))
        self.assertEqual([row["house_price"] for row in rows], [5_320_974_749, 4_220_589_922, 3_412_135_060])
        self.assertEqual([row["loan_status"] for row in rows], ["not_reached", "reached", "reached"])
        self.assertEqual([row["down_payment_month"] for row in rows], [81, 30, 14])
        self.assertEqual([row["loan_month"] for row in rows], [None, 47, 14])
        fixed = summary_rows(
            run_scenarios(scenario_prices(PREDICTION), **USER, down_payment_mode="fixed")
        )
        self.assertEqual([row["loan_status"] for row in fixed], ["not_reached", "cash_first", "reached"])

    def test_fee_follows_each_scenario_price(self):
        # Team plan F08: fee = 0.5% x the price of that month, not of the starting price.
        results = run_scenarios(scenario_prices(PREDICTION), **USER)
        self.assertEqual(results["base"]["arguments"]["transaction_fee_rate"], 0.005)
        base = results["base"]["result"]["history"]
        self.assertEqual(base[0]["transaction_fee"], 21_102_950)
        self.assertEqual(base[12]["house_price"], 4_431_619_418)
        self.assertEqual(base[12]["transaction_fee"], 22_158_097)
        self.assertEqual(base[12]["target_price"], 4_431_619_418 + 22_158_097)
        optimistic = results["optimistic"]["result"]["history"]
        self.assertEqual(optimistic[0]["transaction_fee"], 17_060_675)

    def test_overrides_apply_to_every_scenario(self):
        results = run_scenarios(
            SAME_PRICE, **USER, repayment_method="declining", max_months=24
        )
        for sid, item in results.items():
            with self.subTest(scenario=sid):
                self.assertEqual(item["arguments"]["repayment_method"], "declining")
                self.assertEqual(len(item["result"]["history"]), 25)

    def test_missing_price_raises_error(self):
        with self.assertRaises(ValueError):
            run_scenarios({"base": 3_000_000_000}, **USER)


if __name__ == "__main__":
    unittest.main()
