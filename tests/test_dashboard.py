"""Tests for the dashboard helpers and a headless smoke test of app.py."""

import importlib.util
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from src.simulation.dashboard import (
    SCENARIO_COLORS,
    assumptions_frame,
    comparison_frame,
    duration_text,
    format_months,
    format_percent,
    format_vnd,
    headline_parts,
    loan_milestone_text,
    savings_frame,
    shift_post_promo_rate,
    short_duration,
    to_vnd,
    yearly_schedule_frame,
)
from src.simulation.scenarios import SCENARIO_IDS, load_scenarios, run_scenarios

ROOT = Path(__file__).resolve().parents[1]
SAME_PRICE = {sid: 3_000_000_000 for sid in SCENARIO_IDS}
USER = dict(monthly_income=50_000_000, monthly_expense=15_000_000, initial_savings=200_000_000)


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
        self.assertEqual(short_duration(cash_first, 360), "Không")
        self.assertEqual(short_duration(never, 360), "Hơn 30 năm")
        self.assertEqual(loan_milestone_text(reached, 360), "Tháng 21 (1 năm 9 tháng)")
        self.assertEqual(loan_milestone_text(cash_first, 360), "Không (đủ tiền mua thẳng trước)")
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
            ("8 năm 1 tháng", "nữa là vay mua được căn này."),
        )
        self.assertEqual(headline_parts(self.results(0, 50), 360)[0], "Ngay bây giờ")
        big, sub = headline_parts(self.results(None, 174), 360)
        self.assertEqual(big, "14 năm 6 tháng")
        self.assertIn("đủ tiền mua thẳng", sub)
        self.assertEqual(headline_parts(self.results(None, 0), 360)[0], "Ngay bây giờ")
        self.assertEqual(
            headline_parts(self.results(None, None), 360),
            ("Hơn 30 năm", "vẫn chưa mua được căn này."),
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
        self.assertEqual(frame.loc["Khoản vay", "Cơ sở"], "2,29 tỷ")
        self.assertEqual(frame.loc["Vay được và trả nổi", "Cơ sở"], "Tháng 21 (1 năm 9 tháng)")
        self.assertEqual(
            frame.loc["Vay được và trả nổi", "Thận trọng"], "Không (đủ tiền mua thẳng trước)"
        )
        self.assertEqual(frame.loc["Trả nợ / thu nhập (DTI)", "Thận trọng"], "ngưỡng 36%")

    def test_savings_frame(self):
        base = self.results["base"]
        frame = savings_frame(base)
        self.assertEqual(len(frame), 3 * len(base["result"]["history"]))
        first = frame[frame["Năm"] == 0].set_index("Đường")["Tỷ VND"]
        self.assertAlmostEqual(first["Tiết kiệm"], 0.2)
        # 30% of 3 billion + 15 million fee.
        self.assertAlmostEqual(first["Cần trả trước"], 0.915)
        self.assertAlmostEqual(first["Cần mua thẳng"], 3.015)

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
        app.number_input(key="income").set_value(50.0).run()
        app.number_input(key="expense").set_value(15.0).run()
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        loan_values = [m.value for m in app.metric if m.label == "Vay được và trả nổi"]
        self.assertEqual(loan_values, ["Không", "1 năm 9 tháng", "1 năm"])

    def test_app_falls_back_to_manual_price_when_model_fails(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest

        st.cache_resource.clear()
        broken = mock.Mock(side_effect=ValueError("Model hash mismatch"))
        with mock.patch("src.modeling_v2.predict.load_bundle", broken):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        st.cache_resource.clear()
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        self.assertEqual(len(app.error), 1)
        self.assertIn("Model hash mismatch", app.error[0].value)
        self.assertEqual(app.number_input(key="manual_price").value, 3.0)
        prices = [m.value for m in app.metric if m.label == "Giá bạn nhập"]
        self.assertEqual(prices, ["3,00 tỷ"])


if __name__ == "__main__":
    unittest.main()
