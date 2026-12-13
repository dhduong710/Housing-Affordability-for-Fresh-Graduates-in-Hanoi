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
        self.assertEqual(format_vnd(4_220_589_922), "4,22 tỷ")
        self.assertEqual(format_vnd(1_234_567_890_123), "1.234,57 tỷ")
        self.assertEqual(format_vnd(21_823_817), "21,8 triệu")
        self.assertEqual(format_vnd(950_000), "950.000 đ")
        self.assertEqual(format_vnd(-15_000_000), "-15,0 triệu")
        self.assertEqual(format_vnd(None), "–")

    def test_format_months_and_duration(self):
        self.assertEqual(duration_text(21), "1 năm 9 tháng")
        self.assertEqual(duration_text(24), "2 năm")
        self.assertEqual(duration_text(5), "5 tháng")
        self.assertEqual(format_months(None), "Không đạt")
        self.assertEqual(format_months(0), "Ngay bây giờ")
        self.assertEqual(format_months(21), "Tháng 21 (1 năm 9 tháng)")

    def test_format_percent(self):
        self.assertEqual(format_percent(0.4086), "40,9%")
        self.assertEqual(format_percent(0.43, 0), "43%")
        self.assertEqual(format_percent(None), "–")

    def test_milestone_texts(self):
        reached = {"status": "reached", "month": 21}
        now = {"status": "reached", "month": 0}
        cash_first = {"status": "cash_first", "month": None}
        never = {"status": "not_reached", "month": None}
        self.assertEqual(short_duration(reached, 360), "1 năm 9 tháng")
        self.assertEqual(short_duration(now, 360), "Ngay")
        self.assertEqual(short_duration(cash_first, 360), "Mua thẳng trước")
        self.assertEqual(short_duration(never, 360), "Không đạt trong 30 năm")
        self.assertEqual(loan_milestone_text(reached, 360), "Tháng 21 (1 năm 9 tháng)")
        self.assertEqual(loan_milestone_text(cash_first, 360), "Mua thẳng trước")
        self.assertEqual(loan_milestone_text(never, 600), "Không đạt trong 50 năm")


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
            ("8 năm 1 tháng", "nữa là có khả năng mua bằng khoản vay, theo giả định."),
        )
        self.assertEqual(headline_parts(self.results(0, 50), 360)[0], "Ngay bây giờ")
        big, sub = headline_parts(self.results(None, 174), 360)
        self.assertEqual(big, "14 năm 6 tháng")
        self.assertIn("đủ tiền mua thẳng", sub)
        self.assertEqual(headline_parts(self.results(None, 0), 360)[0], "Ngay bây giờ")
        self.assertEqual(
            headline_parts(self.results(None, None), 360),
            ("Không đạt trong 30 năm", "chưa mua được căn này trong thời gian mô phỏng."),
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
        self.assertEqual(list(frame.columns), ["Thận trọng", "Cơ sở", "Lạc quan"])
        label = "Đạt điều kiện trả nợ mô phỏng"
        # Month 21: all savings except the fee go in, so the loan is 2.25 (not 2.29) billion.
        self.assertEqual(frame.loc["Khoản vay", "Cơ sở"], "2,25 tỷ")
        self.assertEqual(frame.loc["Trả trước tối thiểu", "Cơ sở"], "980,2 triệu")
        self.assertEqual(frame.loc["Trả trước thực tế + phí", "Cơ sở"], "1,03 tỷ")
        self.assertEqual(frame.loc[label, "Cơ sở"], "Tháng 21 (1 năm 9 tháng)")
        self.assertEqual(frame.loc[label, "Thận trọng"], "Tháng 60 (5 năm)")
        self.assertEqual(frame.loc["Trả nợ / thu nhập (DTI)", "Thận trọng"], "35,8% (ngưỡng 36%)")
        fixed = comparison_frame(run_scenarios(SAME_PRICE, **USER, down_payment_mode="fixed"))
        self.assertEqual(fixed.loc[label, "Thận trọng"], "Mua thẳng trước")
        self.assertEqual(fixed.loc["Trả nợ / thu nhập (DTI)", "Thận trọng"], "ngưỡng 36%")
        self.assertEqual(fixed.loc["Khoản vay", "Cơ sở"], "2,29 tỷ")

    def test_savings_frame(self):
        base = self.results["base"]
        frame = savings_frame(base)
        self.assertEqual(len(frame), 3 * len(base["result"]["history"]))
        first = frame[frame["Năm"] == 0].set_index("Đường")["Tỷ VND"]
        self.assertAlmostEqual(first["Tiết kiệm"], 0.2)
        # 30% of 3 billion + 15 million fee.
        self.assertAlmostEqual(first["Cần trả trước tối thiểu"], 0.915)
        self.assertAlmostEqual(first["Cần mua thẳng"], 3.015)

    def test_savings_chart_includes_reserve_in_both_purchase_targets(self):
        base = run_scenarios(SAME_PRICE, **USER, reserve=500_000_000, max_months=12)["base"]
        frame = savings_frame(base)
        first = frame[frame["Năm"] == 0].set_index("Đường")["Tỷ VND"]
        self.assertAlmostEqual(first["Tiết kiệm"], 0.2)
        self.assertAlmostEqual(first["Cần trả trước tối thiểu"], 1.415)
        self.assertAlmostEqual(first["Cần mua thẳng"], 3.515)

    def test_yearly_schedule_frame(self):
        loan = self.results["base"]["result"]["loan"]
        yearly = yearly_schedule_frame(loan)
        self.assertEqual(len(yearly), 25)
        self.assertEqual(yearly["Trả gốc"].sum(), loan["loan_amount"])
        self.assertEqual(yearly["Trả lãi"].sum(), loan["total_interest"])
        self.assertEqual(yearly["Dư nợ cuối năm"].iloc[-1], 0)

    def test_assumptions_frame(self):
        frame = assumptions_frame(load_scenarios())
        self.assertEqual(len(frame), 30)
        base = frame[frame["Kịch bản"] == "Cơ sở"].set_index("Tham số")
        self.assertEqual(base.loc["Lãi vay sau ưu đãi", "Giá trị"], "10,75%")
        self.assertEqual(base.loc["Kỳ hạn vay", "Giá trị"], "300 tháng")
        self.assertEqual(base.loc["Tăng lương mỗi năm", "Giá trị"], "7%")
        self.assertEqual(base.loc["Lệ phí trước bạ", "Loại"], "Quan sát")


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
        row = frame[(frame["Kịch bản"] == "Cơ sở") & (frame["Tham số"].str.contains("DTI"))]
        self.assertEqual(row["Giá trị"].tolist(), ["50%"])
        self.assertEqual(row["Loại"].tolist(), ["Bạn nhập"])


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
        at_loan = frame[frame["Năm"] == loan["month"] / 12].set_index("Đường")["Triệu VND"]
        self.assertAlmostEqual(at_loan["Thu nhập"], loan["income"] / 1e6)
        self.assertAlmostEqual(at_loan["Trần trả nợ"], 0.43 * loan["income"] / 1e6)
        needed = at_loan["Trả góp nếu mua tháng đó"]
        self.assertAlmostEqual(needed, loan["max_payment"] / 1e6, places=2)
        self.assertLessEqual(needed, at_loan["Trần trả nợ"])
        # Buffer ceiling: income - that month's expense - minimum buffer (0 here).
        self.assertAlmostEqual(at_loan["Trần theo tiền dư"], (loan["income"] - loan["expense"]) / 1e6)
        self.assertLessEqual(needed, at_loan["Trần theo tiền dư"])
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
        self.assertEqual(list(income.columns), ["Năm", "Đường", "Triệu VND"])
        self.assertEqual(len(income), 0)
        self.assertEqual(len(savings_frame(item)), 3)
        self.assertEqual(headline_parts(results, 360), ("Ngay bây giờ", "bạn đã đủ tiền mua thẳng căn này."))
        frame = comparison_frame(results)
        self.assertEqual(frame.loc["Khoản vay", "Cơ sở"], "–")
        self.assertEqual(frame.loc["Đạt điều kiện trả nợ mô phỏng", "Cơ sở"], "Mua thẳng trước")


class LoanKpiTests(unittest.TestCase):
    """Team plan U03 (loan KPIs) and F09 (deficit warning)."""

    def test_loan_kpis_of_base_scenario(self):
        item = run_scenarios(SAME_PRICE, **USER)["base"]
        loan = item["result"]["loan"]
        kpis = dict(loan_kpis(item))
        self.assertEqual(kpis["Mua sau"], "1 năm 9 tháng")
        self.assertEqual(kpis["Giá lúc mua"], "3,27 tỷ")
        self.assertEqual(kpis["Trả trước tối thiểu"], "980,2 triệu")
        self.assertEqual(kpis["Trả trước thực tế"], "1,02 tỷ")
        self.assertEqual(kpis["Lệ phí"], "16,3 triệu")
        self.assertEqual(kpis["Khoản vay"], "2,25 tỷ")
        self.assertEqual(kpis["Trả tháng đầu"], format_vnd(loan["first_payment"]))
        self.assertEqual(kpis["Trả cao nhất"], "21,5 triệu")
        self.assertEqual(kpis["Trả nợ / thu nhập (ngưỡng 43%)"], "40,2%")
        self.assertEqual(kpis["Tiền dư mỗi tháng"], format_vnd(loan["monthly_buffer"]))

    def test_no_kpis_and_a_reason_without_loan(self):
        fixed = run_scenarios(SAME_PRICE, **USER, down_payment_mode="fixed")["conservative"]
        self.assertEqual(loan_kpis(fixed), [])
        self.assertEqual(
            loan_gap_text(fixed, 600),
            "Mua thẳng trước: tháng 163 (13 năm 7 tháng) đã đủ tiền mua thẳng (giá + phí + quỹ dự phòng), "
            "nên không cần vay.",
        )
        self.assertEqual(loan_gap_text(run_scenarios(SAME_PRICE, **USER)["base"], 600), "")

    def test_reason_names_the_failing_condition(self):
        poor = run_scenarios(SAME_PRICE, 12_000_000, 10_000_000, 0, max_months=24)["base"]
        self.assertEqual(
            loan_gap_text(poor, 24), "Không đạt trong 2 năm: chưa đủ tiền trả trước tối thiểu."
        )
        # Savings cover the minimum, but the payment is too high for this income and
        # leaves less than nothing after expenses.
        tight = run_scenarios(
            SAME_PRICE, 20_000_000, 5_000_000, 1_000_000_000, max_months=12
        )["base"]
        text = loan_gap_text(tight, 12)
        self.assertTrue(text.startswith("Không đạt trong 1 năm. Ở tháng cuối mô phỏng (tháng 12)"))
        self.assertIn("khoản trả cao nhất 18,3 triệu vượt trần DTI 8,6 triệu", text)
        self.assertIn("tiền dư -3,3 triệu thấp hơn mức tối thiểu", text)
        self.assertNotIn("chưa đủ trả trước", text)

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
        self.assertEqual(table["Quận/huyện"].tolist(), ["Hà Đông (đang chọn)", "Ba Đình"])
        self.assertEqual(table["Mua thẳng"].tolist(), ["14 năm 6 tháng", "Không đạt trong 30 năm"])
        self.assertEqual(table["Đạt điều kiện trả nợ"].tolist(), ["Mua thẳng trước"] * 2)
        self.assertEqual(table["Thu nhập tối thiểu (DTI)"].tolist()[0], "65,6 triệu")
        chart = district_chart_frame(rows, 360)
        cash = chart[chart["Mốc"] == "Mua thẳng"].set_index("Quận/huyện")
        self.assertEqual(cash.loc["Ba Đình", "Năm"], 30)
        self.assertFalse(cash.loc["Ba Đình", "Đạt"])
        self.assertEqual(cash.loc["Hà Đông", "Thứ tự"], 0)
        self.assertEqual(cash.loc["Ba Đình", "Trạng thái"], "Không đạt trong 30 năm")
        # Cash first: no point for the loan milestone (team plan U04).
        self.assertNotIn("Đạt điều kiện trả nợ", chart["Mốc"].tolist())
        rows[1]["milestones"]["affordable_loan"] = {"status": "reached", "month": 120}
        rows[0]["milestones"]["affordable_loan"] = {"status": "not_reached", "month": None}
        loan = district_chart_frame(rows, 360)
        loan = loan[loan["Mốc"] == "Đạt điều kiện trả nợ"].set_index("Quận/huyện")
        self.assertEqual(loan.loc["Hà Đông", "Năm"], 10)
        self.assertTrue(loan.loc["Hà Đông", "Đạt"])
        self.assertFalse(loan.loc["Ba Đình", "Đạt"])
        self.assertEqual(loan.loc["Ba Đình", "Năm"], 30)


def calculate(app):
    """Press "Tính toán": the financial inputs live in a form and apply on submit."""
    return app.button(key="calc").click().run()


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "streamlit is not installed")
class AppSmokeTests(unittest.TestCase):
    """Run app.py headless: model price -> three scenarios -> page, then a manual price."""

    def test_app_runs_with_model_and_manual_price(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        self.assertEqual(len(app.error), 0, [e.value for e in app.error])
        metrics = {m.label: m.value for m in app.metric}
        self.assertEqual(metrics["Cơ sở"], "4,22 tỷ")

        app.radio(key="price_mode").set_value("Tự nhập").run()
        label = "Đạt điều kiện trả nợ mô phỏng"
        before = [m.value for m in app.metric if m.label == label]
        app.number_input(key="income").set_value(50.0)
        app.number_input(key="expense").set_value(15.0).run()
        # Typed values are not applied before "Tính toán".
        self.assertEqual([m.value for m in app.metric if m.label == label], before)
        # (AppTest drops unsubmitted form values on a plain run, so type them again.)
        app.number_input(key="income").set_value(50.0)
        app.number_input(key="expense").set_value(15.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        loan_values = [m.value for m in app.metric if m.label == label]
        self.assertEqual(loan_values, ["5 năm", "1 năm 9 tháng", "1 năm"])
        # The old rule (down payment fixed at the minimum ratio) is still available.
        app.radio(key="down_mode").set_value("Đúng tỷ lệ tối thiểu")
        calculate(app)
        loan_values = [m.value for m in app.metric if m.label == label]
        self.assertEqual(loan_values, ["Mua thẳng trước", "1 năm 9 tháng", "1 năm"])

    def test_app_base_inputs_and_district_comparison(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        labels = [e.label for e in app.expander]
        self.assertIn("So sánh khu vực", labels)

        def district_tables():
            return [d.value for d in app.dataframe if "Quận/huyện" in d.value.columns]

        # Not computed on page load, only when asked.
        self.assertEqual(district_tables(), [])
        app.button(key="compare_districts").click().run()
        districts = district_tables()
        self.assertEqual(len(districts), 1)
        self.assertEqual(len(districts[0]), 16)
        self.assertIn("Hà Đông (đang chọn)", districts[0]["Quận/huyện"].tolist())

        # One factor changed, as in reports/simulation_app.md section 4.5 (2% house prices).
        app.number_input(key="house_growth").set_value(2.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        captions = [c.value for c in app.caption if c.value.startswith("Đủ trả trước")]
        self.assertEqual(captions[1], "Đủ trả trước: 4 năm 7 tháng  \nMua thẳng: 11 năm 4 tháng")
        # The old district results are hidden until recomputed with the new inputs.
        self.assertEqual(district_tables(), [])
        self.assertTrue(any("Bấm “Tính so sánh khu vực” để tính lại" in i.value for i in app.info))
        app.button(key="compare_districts").click().run()
        self.assertEqual(len(district_tables()), 1)
        app.button(key="reset_base").click().run()
        self.assertEqual(app.number_input(key="house_growth").value, 5.0)

    def test_app_buys_outright_when_savings_cover_the_price(self):
        # Team plan F02: price 3 bn, 100% down payment, savings cover price + 0.5% fee
        # (15m) -> cash now, no loan.
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        app.radio(key="price_mode").set_value("Tự nhập").run()
        app.number_input(key="savings").set_value(3015.0)
        app.number_input(key="down_payment").set_value(100.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        headline = next(h.value for h in app.get("html") if "answer" in h.value)
        self.assertIn("Ngay bây giờ", headline)
        self.assertIn("đủ tiền mua thẳng", headline)
        label = "Đạt điều kiện trả nợ mô phỏng"
        self.assertEqual(
            [m.value for m in app.metric if m.label == label][1], "Mua thẳng trước"
        )

        # Keeping 500m delays cash; base assumptions are flat for a hand-worked result.
        app.number_input(key="reserve").set_value(500.0)
        for key in ("salary_growth", "house_growth", "savings_rate"):
            app.number_input(key=key).set_value(0.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        headline = next(h.value for h in app.get("html") if "answer" in h.value)
        self.assertIn("2 năm 10 tháng", headline)
        self.assertIn("đủ tiền mua thẳng", headline)
        captions = [c.value for c in app.caption if c.value.startswith("Đủ trả trước")]
        self.assertEqual(captions[1], "Đủ trả trước: 2 năm 10 tháng  \nMua thẳng: 2 năm 10 tháng")

        # Exactly price + fee + reserve: cash is possible now, with no loan.
        app.number_input(key="savings").set_value(3515.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        headline = next(h.value for h in app.get("html") if "answer" in h.value)
        self.assertIn("Ngay bây giờ", headline)
        self.assertIn("đủ tiền mua thẳng", headline)

    def test_app_warns_about_deficit_and_shows_loan_kpis(self):
        # Team plan F09, U03, U05: expenses above income, then the new inputs.
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        app.number_input(key="expense").set_value(40.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        warnings = [w.value for w in app.warning]
        self.assertTrue(any("Thu nhập không lớn hơn chi tiêu" in w for w in warnings), warnings)
        self.assertTrue(any("bị âm từ tháng" in w for w in warnings), warnings)
        app.number_input(key="expense").set_value(10.0)
        app.number_input(key="expense_growth").set_value(3.0)
        app.number_input(key="savings_rate").set_value(5.0)
        app.number_input(key="fee_rate").set_value(1.0)
        calculate(app)
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        self.assertEqual(len(app.warning), 0, [w.value for w in app.warning])
        # The conservative scenario has no loan: the reason is shown instead of KPIs.
        self.assertTrue(any("Không đạt trong 30 năm" in i.value for i in app.info))
        kpi_html = [h.value for h in app.get("html") if "Trả trước thực tế" in h.value]
        self.assertEqual(len(kpi_html), 2)  # base and optimistic loans

    def test_app_shows_data_and_model_tabs(self):
        # Team plan U01-U02: header and the three tabs; EDA and ML are read from files.
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        labels = [t.label for t in app.tabs]
        for label in ("Lập kế hoạch mua nhà", "Khám phá dữ liệu", "Mô hình & đánh giá"):
            self.assertIn(label, labels)
        self.assertTrue(any("HUST" in h.value for h in app.get("html")))
        self.assertEqual(len(app.get("image")), 8)  # the 8 EDA figures
        tables = [frame.value for frame in app.dataframe]
        comparison = next(t for t in tables if "Holdout MAE (tỷ)" in t.columns)
        self.assertEqual(comparison["Mô hình"].tolist(), ["RF v1", "LightGBM v2"])
        self.assertEqual(comparison["CV MAE (tỷ)"].tolist(), ["1,437", "1,254"])
        self.assertEqual(comparison["Holdout MAE (tỷ)"].tolist(), ["1,403", "1,265"])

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
        prices = [m.value for m in app.metric if m.label == "Giá bạn nhập"]
        self.assertEqual(prices, ["3,00 tỷ"])
        self.assertNotIn("So sánh khu vực", [e.label for e in app.expander])


if __name__ == "__main__":
    unittest.main()
