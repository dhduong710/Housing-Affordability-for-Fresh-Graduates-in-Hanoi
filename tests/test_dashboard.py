"""Tests for the dashboard helpers and a headless smoke test of app.py."""

import importlib.util
import tomllib
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from src.simulation.dashboard import (
    BASE_INPUTS,
    SCENARIO_COLORS,
    assumptions_frame,
    comparison_frame,
    deficit_month,
    district_chart_frame,
    district_frame,
    duration_text,
    format_months,
    format_percent,
    format_vnd,
    from_percent,
    headline_parts,
    highest_payment,
    income_frame,
    largest_wards,
    loan_gap_text,
    loan_income_needed,
    loan_kpis,
    loan_milestone_text,
    savings_frame,
    shift_post_promo_rate,
    short_duration,
    simulate_base,
    to_vnd,
    with_base_inputs,
    yearly_schedule_frame,
)
from src.simulation.scenarios import SCENARIO_IDS, load_scenarios, run_scenarios

ROOT = Path(__file__).resolve().parents[1]
SAME_PRICE = {sid: 3_000_000_000 for sid in SCENARIO_IDS}
USER = {"monthly_income": 50_000_000, "monthly_expense": 15_000_000, "initial_savings": 200_000_000}


class ConversionTests(unittest.TestCase):
    def test_to_vnd(self):
        self.assertEqual(to_vnd(25.5, "trieu"), 25_500_000)
        self.assertEqual(to_vnd(3, "ty"), 3_000_000_000)
        self.assertEqual(to_vnd(0.1, "ty"), 100_000_000)
        self.assertEqual(to_vnd(4.2205899225, "ty"), 4_220_589_923)

    def test_to_vnd_rejects_bad_input(self):
        for args in ((1, "usd"), (-1, "trieu"), (float("nan"), "ty")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                to_vnd(*args)
        for amount in ("3", True, None):
            with self.subTest(amount=amount), self.assertRaises(TypeError):
                to_vnd(amount, "ty")


class FormatTests(unittest.TestCase):
    def test_format_vnd(self):
        self.assertEqual(format_vnd(4_220_589_922), "4.22 billion VND")
        self.assertEqual(format_vnd(1_234_567_890_123), "1,234.57 billion VND")
        self.assertEqual(format_vnd(21_823_817), "21.8 million VND")
        self.assertEqual(format_vnd(950_000), "950,000 VND")
        self.assertEqual(format_vnd(-15_000_000), "-15.0 million VND")
        self.assertEqual(format_vnd(None), "–")

    def test_format_months_and_duration(self):
        self.assertEqual(duration_text(21), "1 year 9 months")
        self.assertEqual(duration_text(24), "2 years")
        self.assertEqual(duration_text(5), "5 months")
        self.assertEqual(format_months(None), "Not reached")
        self.assertEqual(format_months(0), "Today")
        self.assertEqual(format_months(21), "Month 21 (1 year 9 months)")

    def test_format_percent(self):
        self.assertEqual(format_percent(0.4086), "40.9%")
        self.assertEqual(format_percent(0.43, 0), "43%")
        self.assertEqual(format_percent(None), "–")

    def test_milestone_texts(self):
        reached = {"status": "reached", "month": 21}
        now = {"status": "reached", "month": 0}
        cash_first = {"status": "cash_first", "month": None}
        never = {"status": "not_reached", "month": None}
        self.assertEqual(short_duration(reached, 360), "1 year 9 months")
        self.assertEqual(short_duration(now, 360), "Today")
        self.assertEqual(short_duration(cash_first, 360), "Cash purchase first")
        self.assertEqual(short_duration(never, 360), "Not within 30 years")
        self.assertEqual(loan_milestone_text(reached, 360), "Month 21 (1 year 9 months)")
        self.assertEqual(loan_milestone_text(cash_first, 360), "Cash purchase first")
        self.assertEqual(loan_milestone_text(never, 600), "Not within 50 years")


class HeadlineTests(unittest.TestCase):
    @staticmethod
    def results(loan, cash):
        milestones = {
            "affordable_loan": {"status": "reached" if loan is not None else "cash_first",
                                "month": loan},
            "cash": {"status": "reached" if cash is not None else "not_reached", "month": cash},
        }
        return {"base": {"result": {"milestones": milestones}}}

    def test_headline_parts(self):
        self.assertEqual(
            headline_parts(self.results(97, 105), 360),
            ("8 years 1 month", "Until the simulated mortgage repayment criteria are met."),
        )
        self.assertEqual(headline_parts(self.results(0, 50), 360)[0], "Today")
        big, sub = headline_parts(self.results(None, 174), 360)
        self.assertEqual(big, "14 years 6 months")
        self.assertIn("cash target", sub)
        self.assertEqual(headline_parts(self.results(None, 0), 360)[0], "Today")
        self.assertEqual(
            headline_parts(self.results(None, None), 360),
            ("Not within 30 years", "Neither purchase option meets the criteria within this simulation horizon."),
        )


class ThemeTests(unittest.TestCase):
    def test_scenario_colours_are_in_theme(self):
        with open(ROOT / ".streamlit" / "config.toml", "rb") as file:
            theme = tomllib.load(file)["theme"]
        self.assertEqual(len(set(SCENARIO_COLORS.values())), 3)
        for sid, colour in SCENARIO_COLORS.items():
            with self.subTest(scenario=sid):
                self.assertIn(colour, theme["chartCategoricalColors"])


class StressTestTests(unittest.TestCase):
    def test_shift_post_promo_rate_returns_copy(self):
        scenarios = load_scenarios()
        shifted = shift_post_promo_rate(scenarios, 1.5)
        self.assertEqual(shifted["base"]["parameters"]["post_promo_rate"], 0.1225)
        self.assertEqual(shifted["conservative"]["parameters"]["post_promo_rate"], 0.13)
        self.assertEqual(scenarios["base"]["parameters"]["post_promo_rate"], 0.1075)
        self.assertEqual(shift_post_promo_rate(scenarios, 0), scenarios)

    def test_app_stress_table_matches_effective_rates(self):
        raw = load_scenarios()
        frame = assumptions_frame(raw, rate_shift=1.5)
        rates = frame[frame["Parameter"] == "Post-promotion loan rate"]
        self.assertEqual(rates["Value"].tolist()[:2], ["13%", "12.25%"])
        self.assertEqual(rates["Type"].tolist(), ["Stress test"] * 3)
        self.assertEqual(raw["base"]["parameters"]["post_promo_rate"], 0.1075)

    def test_shift_rejects_bad_points(self):
        with self.assertRaises(ValueError):
            shift_post_promo_rate(load_scenarios(), -1)
        with self.assertRaises(TypeError):
            shift_post_promo_rate(load_scenarios(), "1")


class TableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = run_scenarios(SAME_PRICE, **USER)

    def test_comparison_frame(self):
        frame = comparison_frame(self.results)
        self.assertEqual(list(frame.columns), ["Conservative", "Base", "Optimistic"])
        label = "Affordable mortgage (simulated)"
        # Month 21: all savings except the fee go in, so the loan is 2.25 (not 2.29) billion.
        self.assertEqual(frame.loc["Loan amount", "Base"], "2.25 billion VND")
        self.assertEqual(frame.loc["Minimum down payment", "Base"], "980.2 million VND")
        self.assertEqual(frame.loc["Actual down payment + fees", "Base"], "1.03 billion VND")
        self.assertEqual(frame.loc[label, "Base"], "Month 21 (1 year 9 months)")
        self.assertEqual(frame.loc[label, "Conservative"], "Month 60 (5 years)")
        self.assertEqual(frame.loc["Debt-to-income ratio (DTI)", "Conservative"], "35.8% (limit 36%)")
        fixed = comparison_frame(run_scenarios(SAME_PRICE, **USER, down_payment_mode="fixed"))
        self.assertEqual(fixed.loc[label, "Conservative"], "Cash purchase first")
        self.assertEqual(fixed.loc["Debt-to-income ratio (DTI)", "Conservative"], "limit 36%")
        self.assertEqual(fixed.loc["Loan amount", "Base"], "2.29 billion VND")

    def test_savings_frame(self):
        base = self.results["base"]
        frame = savings_frame(base)
        self.assertEqual(len(frame), 3 * len(base["result"]["history"]))
        first = frame[frame["Year"] == 0].set_index("Series")["Billion VND"]
        self.assertAlmostEqual(first["Savings"], 0.2)
        # 30% of 3 billion + 15 million fee.
        self.assertAlmostEqual(first["Down payment target"], 0.915)
        self.assertAlmostEqual(first["Cash purchase target"], 3.015)

    def test_savings_chart_includes_reserve_in_both_purchase_targets(self):
        base = run_scenarios(SAME_PRICE, **USER, reserve=500_000_000, max_months=12)["base"]
        frame = savings_frame(base)
        first = frame[frame["Year"] == 0].set_index("Series")["Billion VND"]
        self.assertAlmostEqual(first["Savings"], 0.2)
        self.assertAlmostEqual(first["Down payment target"], 1.415)
        self.assertAlmostEqual(first["Cash purchase target"], 3.515)

    def test_yearly_schedule_frame(self):
        loan = self.results["base"]["result"]["loan"]
        yearly = yearly_schedule_frame(loan)
        self.assertEqual(len(yearly), 25)
        self.assertEqual(yearly["Principal"].sum(), loan["loan_amount"])
        self.assertEqual(yearly["Interest"].sum(), loan["total_interest"])
        self.assertEqual(yearly["Year-end balance"].iloc[-1], 0)

    def test_assumptions_frame(self):
        frame = assumptions_frame(load_scenarios())
        self.assertEqual(len(frame), 30)
        base = frame[frame["Scenario"] == "Base"].set_index("Parameter")
        self.assertEqual(base.loc["Post-promotion loan rate", "Value"], "10.75%")
        self.assertEqual(base.loc["Loan term", "Value"], "300 months")
        self.assertEqual(base.loc["Annual salary growth", "Value"], "7%")
        self.assertEqual(base.loc["Registration fee", "Type"], "Observed")


class BaseInputTests(unittest.TestCase):
    """Base-scenario values typed in the app (Project Description, section 4.4)."""

    def test_from_percent(self):
        self.assertEqual(from_percent(7.5), 0.075)
        self.assertEqual(from_percent(10.75), 0.1075)
        self.assertEqual(from_percent(0), 0.0)
        for bad in (-1, float("nan")):
            with self.assertRaises(ValueError):
                from_percent(bad)
        with self.assertRaises(TypeError):
            from_percent(True)

    def test_app_defaults_round_trip_to_config(self):
        # The app shows config values as percent and reads them back: nothing changes.
        base = load_scenarios()["base"]["parameters"]
        typed = {}
        for name in BASE_INPUTS:
            if name in ("promo_months", "loan_term_months"):
                typed[name] = base[name]
            else:
                typed[name] = from_percent(float(Decimal(str(base[name])) * 100))
        _, changed = with_base_inputs(load_scenarios(), typed)
        self.assertEqual(changed, [])

    def test_only_base_scenario_changes(self):
        scenarios = load_scenarios()
        edited, changed = with_base_inputs(
            scenarios, {"annual_house_price_growth": 0.02, "max_dti": 0.5}
        )
        self.assertEqual(changed, ["annual_house_price_growth", "max_dti"])
        self.assertEqual(edited["base"]["parameters"]["annual_house_price_growth"], 0.02)
        self.assertEqual(edited["base"]["parameters"]["max_dti"], 0.5)
        self.assertEqual(scenarios["base"]["parameters"]["max_dti"], 0.43)  # copy
        for sid in ("conservative", "optimistic"):
            self.assertEqual(edited[sid], scenarios[sid])

    def test_bad_values_raise_error(self):
        scenarios = load_scenarios()
        for values, error in (
            ({"loan_term_months_typo": 300}, ValueError),
            ({"annual_savings_rate": -0.01}, ValueError),
            ({"transaction_fee_ratio": 1.0}, ValueError),
            ({"down_payment_ratio": 0}, ValueError),
            ({"max_dti": 1.5}, ValueError),
            ({"post_promo_rate": -0.01}, ValueError),
            ({"loan_term_months": 0}, ValueError),
            ({"promo_months": 1.5}, TypeError),
            ({"promo_rate": "6.5"}, TypeError),
        ):
            with self.assertRaises(error):
                with_base_inputs(scenarios, values)

    def test_edited_values_marked_in_assumptions(self):
        edited, changed = with_base_inputs(load_scenarios(), {"max_dti": 0.5})
        frame = assumptions_frame(edited, changed)
        row = frame[(frame["Scenario"] == "Base") & (frame["Parameter"].str.contains("DTI"))]
        self.assertEqual(row["Value"].tolist(), ["50%"])
        self.assertEqual(row["Type"].tolist(), ["Your input"])


class LoanTestTests(unittest.TestCase):
    def test_income_needed_for_reference_apartment(self):
        # Reference apartment, base scenario: loan 70% of 4.22 bn, highest payment / 43%.
        base = load_scenarios()["base"]["parameters"]
        price = 4_220_589_922
        loan = price - 1_266_176_977  # 30% down payment, rounded half up
        self.assertEqual(highest_payment(loan, base), 28_190_598)
        self.assertEqual(loan_income_needed(price, base), 65_559_530)

    def test_simulate_base_matches_run_scenarios(self):
        scenarios = load_scenarios()
        expected = run_scenarios(SAME_PRICE, **USER, scenarios=scenarios, max_months=360)
        result = simulate_base(3_000_000_000, *USER.values(), scenarios, max_months=360)
        self.assertEqual(result, expected["base"]["result"])

    def test_income_frame_matches_loan_test(self):
        item = run_scenarios(SAME_PRICE, **USER, max_months=120)["base"]
        loan = item["result"]["loan"]
        frame = income_frame(item)
        at_loan = frame[frame["Year"] == loan["month"] / 12].set_index("Series")["Million VND"]
        self.assertAlmostEqual(at_loan["Income"], loan["income"] / 1e6)
        self.assertAlmostEqual(at_loan["DTI repayment ceiling"], 0.43 * loan["income"] / 1e6)
        needed = at_loan["Payment if buying that month"]
        self.assertAlmostEqual(needed, loan["max_payment"] / 1e6, places=2)
        self.assertLessEqual(needed, at_loan["DTI repayment ceiling"])
        # Buffer ceiling: income - that month's expense - minimum buffer (0 here).
        self.assertAlmostEqual(at_loan["Budget repayment ceiling"], (loan["income"] - loan["expense"]) / 1e6)
        self.assertLessEqual(needed, at_loan["Budget repayment ceiling"])
        self.assertEqual(len(frame), 4 * (len(item["result"]["history"]) - 1))  # no month 0


class ZeroLoanTests(unittest.TestCase):
    """Team plan F02: savings already cover the price, so there is no loan."""

    def test_frames_with_only_month_zero(self):
        prices = {sid: 3_000_000_000 for sid in SCENARIO_IDS}
        results = run_scenarios(prices, 25_000_000, 10_000_000, 4_000_000_000)
        item = results["base"]
        self.assertEqual(len(item["result"]["history"]), 1)
        self.assertIsNone(item["result"]["loan"])
        income = income_frame(item)
        self.assertEqual(list(income.columns), ["Year", "Series", "Million VND"])
        self.assertEqual(len(income), 0)
        self.assertEqual(len(savings_frame(item)), 3)
        self.assertEqual(headline_parts(results, 360), ("Today", "Enough savings for the price, fees and cash reserve."))
        frame = comparison_frame(results)
        self.assertEqual(frame.loc["Loan amount", "Base"], "–")
        self.assertEqual(frame.loc["Affordable mortgage (simulated)", "Base"], "Cash purchase first")


class LoanKpiTests(unittest.TestCase):
    """Team plan U03 (loan KPIs) and F09 (deficit warning)."""

    def test_loan_kpis_of_base_scenario(self):
        item = run_scenarios(SAME_PRICE, **USER)["base"]
        loan = item["result"]["loan"]
        kpis = dict(loan_kpis(item))
        self.assertEqual(kpis["Purchase in"], "1 year 9 months")
        self.assertEqual(kpis["Price at purchase"], "3.27 billion VND")
        self.assertEqual(kpis["Minimum down payment"], "980.2 million VND")
        self.assertEqual(kpis["Actual down payment"], "1.02 billion VND")
        self.assertEqual(kpis["Purchase fee"], "16.3 million VND")
        self.assertEqual(kpis["Loan amount"], "2.25 billion VND")
        self.assertEqual(kpis["First payment"], format_vnd(loan["first_payment"]))
        self.assertEqual(kpis["Peak payment"], "21.5 million VND")
        self.assertEqual(kpis["Debt-to-income ratio (limit 43%)"], "40.2%")
        self.assertEqual(kpis["Monthly buffer"], format_vnd(loan["monthly_buffer"]))

    def test_no_kpis_and_a_reason_without_loan(self):
        fixed = run_scenarios(SAME_PRICE, **USER, down_payment_mode="fixed")["conservative"]
        self.assertEqual(loan_kpis(fixed), [])
        self.assertEqual(
            loan_gap_text(fixed, 600),
            "Cash purchase first: by month 163 (13 years 7 months), savings cover the price, fees and cash reserve, "
            "so no mortgage is needed.",
        )
        self.assertEqual(loan_gap_text(run_scenarios(SAME_PRICE, **USER)["base"], 600), "")

    def test_reason_names_the_failing_condition(self):
        poor = run_scenarios(SAME_PRICE, 12_000_000, 10_000_000, 0, max_months=24)["base"]
        self.assertEqual(
            loan_gap_text(poor, 24), "Not within 2 years: the minimum down payment target is not reached."
        )
        # Savings cover the minimum, but the payment is too high for this income and
        # leaves less than nothing after expenses.
        tight = run_scenarios(
            SAME_PRICE, 20_000_000, 5_000_000, 1_000_000_000, max_months=12
        )["base"]
        text = loan_gap_text(tight, 12)
        self.assertTrue(text.startswith("Not within 1 year. In the final simulated month (month 12)"))
        self.assertIn("peak payment of 18.3 million VND exceeds the DTI ceiling of 8.6 million VND", text)
        self.assertIn("monthly buffer of -3.3 million VND is below the required", text)
        self.assertNotIn("available savings", text)

    def test_deficit_month(self):
        short = run_scenarios(SAME_PRICE, 10_000_000, 12_000_000, 50_000_000, max_months=60)
        self.assertEqual(deficit_month(short), 31)  # 50m lasts 25 months of -2m, plus interest
        self.assertIsNone(deficit_month(run_scenarios(SAME_PRICE, **USER)))


class DistrictTests(unittest.TestCase):
    def test_largest_wards(self):
        locations = {
            "A": {"a1": {"n": 5}, "a2": {"n": 9}},
            "B": {"b2": {"n": 3}, "b1": {"n": 3}},
        }
        self.assertEqual(largest_wards(locations), {"A": "a2", "B": "b1"})

    def test_district_tables(self):
        def milestones(down, cash):
            return {
                "down_payment": {"status": "reached", "month": down},
                "affordable_loan": {"status": "cash_first", "month": None},
                "cash": {"status": "reached" if cash else "not_reached", "month": cash},
            }

        rows = [
            {"district": "Ba Đình", "ward": "Giảng Võ mới", "price": 7_000_000_000,
             "selected": False, "milestones": milestones(100, None), "income_needed": 1e8},
            {"district": "Hà Đông", "ward": "Hà Đông mới", "price": 4_220_000_000,
             "selected": True, "milestones": milestones(62, 174), "income_needed": 65_600_000},
        ]
        table = district_frame(rows, 360)
        self.assertEqual(table["District"].tolist(), ["Hà Đông (selected)", "Ba Đình"])
        self.assertEqual(table["Cash purchase"].tolist(), ["14 years 6 months", "Not within 30 years"])
        self.assertEqual(table["Affordable mortgage"].tolist(), ["Cash purchase first"] * 2)
        self.assertEqual(table["Minimum income (DTI)"].tolist()[0], "65.6 million VND")
        chart = district_chart_frame(rows, 360)
        cash = chart[chart["Milestone"] == "Cash purchase"].set_index("District")
        self.assertEqual(cash.loc["Ba Đình", "Year"], 30)
        self.assertFalse(cash.loc["Ba Đình", "Reached"])
        self.assertEqual(cash.loc["Hà Đông", "Order"], 0)
        self.assertEqual(cash.loc["Ba Đình", "Status"], "Not within 30 years")
        # Cash first: no point for the loan milestone (team plan U04).
        self.assertNotIn("Affordable mortgage", chart["Milestone"].tolist())
        rows[1]["milestones"]["affordable_loan"] = {"status": "reached", "month": 120}
        rows[0]["milestones"]["affordable_loan"] = {"status": "not_reached", "month": None}
        loan = district_chart_frame(rows, 360)
        loan = loan[loan["Milestone"] == "Affordable mortgage"].set_index("District")
        self.assertEqual(loan.loc["Hà Đông", "Year"], 10)
        self.assertTrue(loan.loc["Hà Đông", "Reached"])
        self.assertFalse(loan.loc["Ba Đình", "Reached"])
        self.assertEqual(loan.loc["Ba Đình", "Year"], 30)


def summary(app):
    return "".join(h.value for h in app.get("html") if "aria-live" in h.value)


def calculate(app):
    """Press "Check affordability": the financial inputs live in a form and apply on submit."""
    return app.button(key="calc").click().run()


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "streamlit is not installed")
class AppSmokeTests(unittest.TestCase):
    """Run app.py headless: model price -> three scenarios -> page, then a manual price."""

    def test_app_runs_with_model_and_manual_price(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        self.assertEqual(len(app.error), 0, [e.value for e in app.error])
        self.assertIn("4.22 billion VND", summary(app))
        app.radio(key="price_mode").set_value("Your price").run()
        def loan_values():
            table = next(d.value for d in app.dataframe if "Base" in d.value.columns)
            return table.loc["Affordable mortgage (simulated)"].tolist()
        before = loan_values()
        app.number_input(key="income").set_value(50.0)
        app.number_input(key="expense").set_value(15.0).run()
        self.assertEqual(loan_values(), before)
        app.number_input(key="income").set_value(50.0)
        app.number_input(key="expense").set_value(15.0)
        calculate(app)
        self.assertFalse(app.exception)
        expected = ["Month 60 (5 years)", "Month 21 (1 year 9 months)", "Month 12 (1 year)"]
        self.assertEqual(loan_values(), expected)
        app.radio(key="down_mode").set_value("Pay the minimum percentage")
        calculate(app)
        self.assertEqual(loan_values(), ["Cash purchase first", *expected[1:]])

    def test_app_base_inputs_and_district_comparison(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        labels = [e.label for e in app.expander]
        self.assertIn("Compare districts", labels)

        def district_tables():
            return [d.value for d in app.dataframe if "District" in d.value.columns]

        # Not computed on page load, only when asked.
        self.assertEqual(district_tables(), [])
        app.button(key="compare_districts").click().run()
        districts = district_tables()
        self.assertEqual(len(districts), 1)
        self.assertEqual(len(districts[0]), 16)
        self.assertIn("Hà Đông (selected)", districts[0]["District"].tolist())

        # One factor changed, as in reports/simulation_app.md section 4.5 (2% house prices).
        app.number_input(key="house_growth").set_value(2.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        self.assertIn("4 years 7 months", summary(app))
        self.assertIn("11 years 4 months", summary(app))
        # The old district results are hidden until recomputed with the new inputs.
        self.assertEqual(district_tables(), [])
        self.assertTrue(any("to refresh the results" in i.value for i in app.info))
        app.button(key="compare_districts").click().run()
        self.assertEqual(len(district_tables()), 1)
        app.button(key="reset_base").click().run()
        self.assertEqual(app.number_input(key="house_growth").value, 5.0)

    def test_app_buys_outright_when_savings_cover_the_price(self):
        # Team plan F02: price 3 bn, 100% down payment, savings cover price + 0.5% fee
        # (15m) -> cash now, no loan.
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        app.radio(key="price_mode").set_value("Your price").run()
        app.number_input(key="savings").set_value(3015.0)
        app.number_input(key="down_payment").set_value(100.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        headline = summary(app)
        self.assertIn("Today", headline)
        self.assertIn("Full cash purchase", headline)
        self.assertIn("Cash purchase first", summary(app))

        # Keeping 500m delays cash; base assumptions are flat for a hand-worked result.
        app.number_input(key="reserve").set_value(500.0)
        for key in ("salary_growth", "house_growth", "savings_rate"):
            app.number_input(key=key).set_value(0.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        headline = summary(app)
        self.assertIn("2 years 10 months", headline)
        self.assertIn("Full cash purchase", headline)
        self.assertEqual(summary(app).count("2 years 10 months"), 3)

        # Exactly price + fee + reserve: cash is possible now, with no loan.
        app.number_input(key="savings").set_value(3515.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        headline = summary(app)
        self.assertIn("Today", headline)
        self.assertIn("Full cash purchase", headline)

    def test_app_warns_about_deficit_and_shows_loan_kpis(self):
        # Team plan F09, U03, U05: expenses above income, then the new inputs.
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        app.number_input(key="expense").set_value(40.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        warnings = [w.value for w in app.warning]
        self.assertTrue(any("Income does not exceed expenses" in w for w in warnings), warnings)
        self.assertTrue(any("become negative from" in w for w in warnings), warnings)
        app.number_input(key="expense").set_value(10.0)
        app.number_input(key="expense_growth").set_value(3.0)
        app.number_input(key="savings_rate").set_value(5.0)
        app.number_input(key="fee_rate").set_value(1.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        self.assertEqual(len(app.warning), 0, [w.value for w in app.warning])
        self.assertEqual(sum("Actual down payment" in h.value for h in app.get("html")), 1)
        app.segmented_control(key="selected_scenario").set_value("conservative").run()
        self.assertTrue(any("Not within 30 years" in i.value for i in app.info))

    def test_app_shows_data_and_model_tabs(self):
        # Team plan U01-U02: header and the three tabs; EDA and ML are read from files.
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        labels = [t.label for t in app.tabs]
        for label in ("Affordability", "Housing market", "Price model"):
            self.assertIn(label, labels)
        self.assertTrue(any("HUST" in h.value for h in app.get("html")))
        self.assertEqual(len(app.get("image")), 8)  # the 8 EDA figures
        tables = [frame.value for frame in app.dataframe]
        comparison = next(t for t in tables if "Holdout MAE (billion VND)" in t.columns)
        self.assertEqual(comparison["Model"].tolist(), ["RF v1", "LightGBM v2"])
        self.assertEqual(comparison["CV MAE (billion VND)"].tolist(), ["1.437", "1.254"])
        self.assertEqual(comparison["Holdout MAE (billion VND)"].tolist(), ["1.403", "1.265"])

    def test_app_falls_back_to_manual_price_when_model_fails(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest

        st.cache_resource.clear()
        broken = mock.Mock(side_effect=ValueError("Model hash mismatch"))
        with mock.patch("src.modeling_v2.predict.load_bundle", broken):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        st.cache_resource.clear()
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        # One error in the sidebar, one in the model tab.
        self.assertEqual(len(app.error), 2)
        self.assertTrue(all("Model hash mismatch" in e.value for e in app.error))
        self.assertEqual(app.number_input(key="manual_price").value, 3.0)
        self.assertIn("3.00 billion VND", summary(app))
        self.assertNotIn("Compare districts", [e.label for e in app.expander])


if __name__ == "__main__":
    unittest.main()
