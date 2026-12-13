"""Dashboard: when can a fresh graduate afford an apartment in Hanoi?

Run from the repository root (PowerShell):
    $env:PYTHONUTF8=1
    .\\.venv\\Scripts\\python.exe -m streamlit run app.py

Look: shadcn/ui style (github.com/ObservedObserver/streamlit-shadcn-ui), set in
.streamlit/config.toml plus the few styles below. Explanations sit in (?) tooltips and
collapsed sections so the page shows mostly numbers.
"""

import html
import json
from decimal import Decimal

import altair as alt
import pandas as pd
import streamlit as st

from src.simulation.dashboard import (
    LOAN_MILESTONE_LABEL,
    SCENARIO_COLORS,
    assumptions_frame,
    comparison_frame,
    district_chart_frame,
    deficit_month,
    district_frame,
    format_months,
    format_vnd,
    from_percent,
    headline_parts,
    income_frame,
    largest_wards,
    loan_gap_text,
    loan_income_needed,
    loan_kpis,
    savings_frame,
    shift_post_promo_rate,
    short_duration,
    simulate_base,
    to_vnd,
    with_base_inputs,
    yearly_schedule_frame,
)
from src.simulation.project_tabs import (
    HOUSING_FIGURES,
    INPUT_SCHEMA,
    SALARY_FIGURES,
    cv_candidates_frame,
    figure_path,
    model_comparison_frame,
    model_facts,
    price_band_frame,
    winner,
)
from src.simulation.scenarios import (
    SCENARIO_IDS,
    SCENARIO_LABELS,
    load_scenarios,
    run_scenarios,
    scenario_prices,
)

st.set_page_config(page_title="Khi nào mua được nhà?", page_icon=":material/apartment:", layout="wide")

st.html(
    """<style>
[data-testid="stMainBlockContainer"] { max-width: 1180px; }
[data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; font-weight: 700; }
[data-testid="stMetricLabel"] p { color: #71717a; }
div[class*="st-key-card-"], div[class*="st-key-chart-"] {
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
}
.answer { margin: 0.5rem 0 1.5rem 0; }
.answer .label { color: #71717a; font-size: 0.875rem; font-weight: 500; }
.answer .big { color: #09090b; font-size: 3rem; font-weight: 700; line-height: 1.15;
  letter-spacing: -0.02em; }
.answer .sub { color: #52525b; font-size: 1.05rem; }
.hust { background: #a6192e; border-bottom: 4px solid #f2c75c; border-radius: 10px;
  padding: 0.85rem 1.2rem; margin-bottom: 0.75rem; }
.hust .org { color: #f2c75c; font-size: 0.8rem; font-weight: 600; letter-spacing: 0.04em; }
.hust .name { color: #ffffff; font-size: 1.15rem; font-weight: 700; }
.kpis { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0.9rem 1rem; }
.kpis .k { color: #71717a; font-size: 0.8rem; }
.kpis .v { color: #09090b; font-size: 1.15rem; font-weight: 700;
  font-variant-numeric: tabular-nums; }
</style>"""
)

TARGET_COLORS = {"Cần trả trước tối thiểu": "#a1a1aa", "Cần mua thẳng": "#52525b"}
PAYMENT_COLORS = {
    "Trần trả nợ": "#a1a1aa", "Trần theo tiền dư": "#009689", "Trả góp nếu mua tháng đó": "#52525b",
}
MILESTONE_COLORS = {
    "Đủ trả trước": "#a1a1aa", "Đạt điều kiện trả nợ": "#f54900", "Mua thẳng": "#18181b",
}
# Widget keys of the base-scenario inputs, cleared by the "Về mặc định" button.
BASE_KEYS = (
    "salary_growth", "house_growth", "down_payment", "term_years",
    "promo_rate", "promo_months", "post_rate", "dti", "savings_rate", "fee_rate",
)
REPAYMENT_COLORS = {"Trả gốc": "#009689", "Trả lãi": "#f54900"}
PRICE_HELP = {
    "conservative": "Mức cao của mô hình, dùng cho kịch bản thận trọng.",
    "base": "Giá mô hình dự đoán, dùng cho kịch bản cơ sở.",
    "optimistic": "Mức thấp của mô hình, dùng cho kịch bản lạc quan.",
}
LOAN_HELP = (
    "Tháng đầu tiên đủ tiền trả trước tối thiểu, khoản trả góp cao nhất không vượt ngưỡng "
    "nợ/thu nhập (DTI) và còn đủ tiền dư sau chi tiêu. Đây chỉ là kiểm tra theo giả định, "
    "không phải ngân hàng duyệt vay. 'Mua thẳng trước' nghĩa là đủ tiền mua thẳng trước "
    "khi khoản vay đạt điều kiện."
)
DOWN_MODES = {"Dùng hết tiền có (vay ít nhất)": "minimum", "Đúng tỷ lệ tối thiểu": "fixed"}
DISCLAIMER = (
    "Ước tính theo giả định, không phải tư vấn tài chính hay cam kết cho vay. DTI, tiền dư và "
    "lịch lãi chỉ là kiểm tra theo giả định; chưa xét hồ sơ, tuổi, định giá, hạn mức và phê "
    "duyệt tín dụng của ngân hàng. Giá mô hình là giá rao bán, không phải giá giao dịch."
)


@st.cache_resource
def get_model():
    """Load the M5-v2 model once (README_ML_FINAL.md, M6 integration contract)."""
    from src.modeling_v2.predict import load_bundle

    return load_bundle()


@st.cache_data
def get_scenarios():
    return load_scenarios()


def scenarios_for(base_values, rate_shift):
    """Config scenarios with the user's base-scenario values and the rate stress test."""
    scenarios, _ = with_base_inputs(get_scenarios(), dict(base_values))
    return shift_post_promo_rate(scenarios, rate_shift)


@st.cache_data
def simulate(prices, income, expense, savings, base_values, rate_shift, method, buffer,
             max_months, down_mode="minimum", reserve=0, expense_growth=0.0):
    scenarios = scenarios_for(base_values, rate_shift)
    return run_scenarios(
        prices,
        income,
        expense,
        savings,
        scenarios,
        repayment_method=method,
        min_monthly_buffer=buffer,
        max_months=max_months,
        down_payment_mode=down_mode,
        reserve=reserve,
        annual_expense_growth=expense_growth,
    )


@st.cache_data(show_spinner="Đang so sánh các khu vực…")
def compare_districts(area, rooms, district, ward, income, expense, savings, base_values,
                      rate_shift, method, buffer, max_months, down_mode="minimum", reserve=0,
                      expense_growth=0.0):
    """Same apartment in every district (its ward with the most listings), base scenario.

    Districts the model cannot price or flags as sparse are skipped (except the one
    the user chose, which uses the user's ward).
    """
    from src.modeling_v2.predict import predict_price

    model, meta = get_model()
    scenarios = scenarios_for(base_values, rate_shift)
    wards = largest_wards(meta["locations"])
    wards[district] = ward
    rows, skipped = [], []
    for name in sorted(wards):
        try:
            prediction = predict_price(
                model, meta, area_m2=area, district_normalized=name,
                ward_normalized=wards[name], **dict(rooms),
            )
        except ValueError:
            skipped.append(name)
            continue
        if prediction["warnings"] and name != district:
            skipped.append(name)
            continue
        price = scenario_prices(prediction)["base"]
        result = simulate_base(
            price, income, expense, savings, scenarios,
            repayment_method=method, min_monthly_buffer=buffer, max_months=max_months,
            down_payment_mode=down_mode, reserve=reserve,
            annual_expense_growth=expense_growth,
        )
        rows.append(
            {
                "district": name,
                "ward": wards[name],
                "price": price,
                "selected": name == district,
                "milestones": result["milestones"],
                "income_needed": loan_income_needed(
                    price, scenarios["base"]["parameters"], method
                ),
            }
        )
    return rows, skipped


def reset_base_inputs():
    for key in BASE_KEYS:
        st.session_state.pop(key, None)


def percent(value: float) -> float:
    """0.1075 -> 10.75 for a number input."""
    return float(Decimal(str(value)) * 100)


def show_facts(facts):
    """A grid of small label/value pairs (same look as the loan KPIs)."""
    cells = "".join(
        f'<div><div class="k">{html.escape(label)}</div><div class="v">{html.escape(value)}</div></div>'
        for label, value in facts
    )
    st.html(f'<div class="kpis">{cells}</div>')


def show_figures(figures):
    for name, caption in figures:
        path = figure_path(name)
        if path.exists():
            st.image(str(path), caption=caption)
        else:
            st.caption(f"Thiếu hình {name}.")


def render_data_tab():
    """Team plan U02: EDA of Member 4, shown as delivered (not recomputed)."""
    st.subheader("Khám phá dữ liệu")
    st.caption(
        "Hình và số liệu lấy nguyên từ báo cáo EDA của Thành viên 4 "
        "(`reports/eda_findings.md`): tin rao bán chung cư Batdongsan.com.vn và tin tuyển dụng "
        "TopCV, tháng 11/2026. App không tính lại."
    )
    st.info(
        "Các hình đã theo bản dữ liệu 11.051 tin nhà (giống mô hình M5); phần chữ của báo cáo "
        "EDA vẫn ghi 11.424 tin và chờ Thành viên 4 cập nhật (F05). Số về nhà dưới đây lấy "
        "theo hình H01."
    )
    show_facts([
        ("Tin nhà thu thập", "15.723"),
        ("Tin nhà dùng phân tích", "11.051"),
        ("Giá rao trung vị", "6,40 tỷ"),
        ("Đơn giá trung vị", "75,71 triệu/m²"),
        ("Tin tuyển dụng thu thập", "17.131"),
        ("Tin Hà Nội, 0–12 tháng KN", "4.348"),
        ("Có khoảng lương so sánh được", "3.204"),
        ("Lương quảng cáo trung vị", "13,5 triệu/tháng"),
    ])
    st.caption(
        "Giá là giá rao bán, không phải giá giao dịch. Lương là lương quảng cáo (trung điểm "
        "khoảng lương), không rõ gross hay net, không phải lương thực nhận."
    )
    with st.expander("Giá nhà", expanded=True):
        show_figures(HOUSING_FIGURES)
    with st.expander("Lương Fresher/Entry-level"):
        show_figures(SALARY_FIGURES)


def render_ml_tab():
    """Team plan U02: M5 model and evaluation, read from metadata and result files."""
    st.subheader("Mô hình dự đoán giá và đánh giá")
    try:
        _, meta = get_model()
    except Exception as error:
        st.error(f"Không tải được mô hình ({error}).")
        return
    show_facts(model_facts(meta))
    st.caption(
        f"Dữ liệu `{meta['dataset_version']}`; mô hình học `{meta['target']}` rồi nhân lại "
        f"với diện tích. Cấu hình được chọn: `{winner()}` (CV MAE nhỏ nhất trên tập phát triển). "
        "Holdout là tập kiểm tra cũ đã được xem trước đó: số của v2 trên tập này là hồi cứu, "
        "không phải kiểm định độc lập mới. Phạm vi: giá rao bán, một lần thu thập."
    )
    st.markdown("**So sánh với mô hình đầu tiên (RF v1)**")
    st.dataframe(model_comparison_frame(), hide_index=True, width="stretch")
    st.caption("RF v1: holdout là đánh giá ban đầu. LightGBM v2: cùng holdout, chấm lại sau khi đã chọn mô hình.")
    st.markdown("**Sai số theo nhóm giá (cùng holdout)**")
    st.dataframe(price_band_frame(), hide_index=True, width="stretch")
    st.caption("Sai lệch dương: mô hình đoán cao hơn giá rao. Nhóm < 3 tỷ bị đoán cao trung bình khoảng 0,36 tỷ.")
    with st.expander("Dữ liệu đầu vào của mô hình"):
        st.dataframe(
            pd.DataFrame(INPUT_SCHEMA, columns=["Trường", "Ý nghĩa", "Ghi chú"]),
            hide_index=True, width="stretch",
        )
    with st.expander("Các cấu hình đã so sánh bằng kiểm định chéo"):
        st.dataframe(cv_candidates_frame(), hide_index=True, width="stretch")


# ---------------------------------------------------------------- Sidebar inputs
prediction = None
manual_price = None
with st.sidebar:
    st.subheader("Căn hộ")
    price_mode = st.radio(
        "Giá căn hộ", ["Dự đoán", "Tự nhập"], horizontal=True, key="price_mode",
        help="Dự đoán: mô hình M5-v2 ước tính giá từ khu vực, diện tích và số phòng.",
    )
    if price_mode == "Dự đoán":
        try:
            model, meta = get_model()
        except Exception as error:  # missing package, hash mismatch, encoding...
            st.error(
                f"Không tải được mô hình ({error}). Hãy chọn 'Tự nhập'. "
                "Trên Windows, chạy `$env:PYTHONUTF8=1` trước khi mở app."
            )
            model = meta = None
        if meta is not None:
            locations = meta["locations"]
            districts = sorted(locations)
            # Default: the reference apartment in README_ML_FINAL.md (Hà Đông, 70 m², 2/2).
            district = st.selectbox(
                "Quận/huyện", districts,
                index=districts.index("Hà Đông") if "Hà Đông" in districts else 0,
                key="district",
            )
            wards = sorted(locations[district])
            ward = st.selectbox(
                "Phường/khu vực", wards,
                index=wards.index("Hà Đông mới") if "Hà Đông mới" in wards else 0,
                key="ward",
            )
            support = locations[district][ward]
            low, high = meta["area_range_m2"]
            area = st.number_input(
                "Diện tích (m²)", min_value=float(low), max_value=float(high), value=70.0,
                step=1.0, format="%.0f", key="area",
                help=f"Khu này có {support['n']} tin đăng, diện tích "
                f"{support['area_min']:g}–{support['area_max']:g} m².",
            )
            room_choices = {}
            room_columns = st.columns(2)
            for column, (name, label) in zip(
                room_columns, (("bedrooms", "Phòng ngủ"), ("bathrooms", "Phòng tắm"))
            ):
                lo, hi = meta["room_ranges"][name]
                options = ["Không rõ"] + list(range(int(lo), int(hi) + 1))
                choice = column.selectbox(label, options, index=options.index(2), key=name)
                room_choices[name] = None if choice == "Không rõ" else choice
            try:
                from src.modeling_v2.predict import predict_price

                prediction = predict_price(
                    model, meta, area_m2=area, district_normalized=district,
                    ward_normalized=ward, **room_choices,
                )
            except ValueError as error:
                st.error(f"Mô hình không dự đoán được ({error}). Hãy chọn 'Tự nhập'.")
    if price_mode == "Tự nhập" or prediction is None:
        price_ty = st.number_input(
            "Giá (tỷ VND)", min_value=0.1, value=3.0, step=0.1, format="%.2f",
            key="manual_price",
        )
        manual_price = to_vnd(price_ty, "ty")

    # Team request: edit several values, then compute once ("Tính toán"). The
    # apartment inputs above stay outside the form so the ward list follows the district.
    finance = st.form("finance", border=False)
    with finance:
        st.subheader("Tài chính")
        income = to_vnd(
            st.number_input("Thu nhập mỗi tháng (triệu)", min_value=0.0, value=25.0, step=0.5,
                            format="%.1f", key="income",
                            help="Lương thực nhận, không phải lương đăng tuyển."),
            "trieu",
        )
        expense = to_vnd(
            st.number_input("Chi tiêu mỗi tháng (triệu)", min_value=0.0, value=10.0, step=0.5,
                            format="%.1f", key="expense"),
            "trieu",
        )
        expense_growth = st.number_input(
            "Chi tiêu tăng mỗi năm (%)", min_value=0.0, max_value=20.0, value=0.0, step=0.5,
            format="%.1f", key="expense_growth",
            help="Ví dụ lạm phát. Mặc định 0: chi tiêu giữ nguyên. Tăng sau mỗi 12 tháng, "
            "như lương; áp dụng cho cả 3 kịch bản.",
        )
        savings = to_vnd(
            st.number_input("Tiền tiết kiệm hiện có (triệu)", min_value=0.0, value=200.0,
                            step=10.0, format="%.0f", key="savings"),
            "trieu",
        )

        defaults = get_scenarios()["base"]["parameters"]
        with st.expander("Giả định kịch bản cơ sở"):
            salary_growth = st.number_input(
                "Lương tăng mỗi năm (%)", 0.0, 30.0, percent(defaults["annual_salary_growth"]),
                0.5, format="%.1f", key="salary_growth",
                help="Mặc định 7%: giữa mức tăng 5–10% dự kiến năm 2027 (Robert Walters).",
            )
            house_growth = st.number_input(
                "Giá nhà tăng mỗi năm (%)", 0.0, 30.0,
                percent(defaults["annual_house_price_growth"]), 0.5, format="%.1f",
                key="house_growth", help="Mặc định 5% là giả định của nhóm.",
            )
            down_payment = st.number_input(
                "Trả trước tối thiểu (%)", 10.0, 100.0, percent(defaults["down_payment_ratio"]),
                5.0, format="%.0f", key="down_payment",
                help="Phần giá nhà ít nhất phải tự trả; ngân hàng cho vay tối đa phần còn lại.",
            )
            term_years = st.number_input(
                "Kỳ hạn vay (năm)", 1, 35, defaults["loan_term_months"] // 12, 1,
                key="term_years",
            )
            promo_rate = st.number_input(
                "Lãi vay ưu đãi (%/năm)", 0.0, 30.0, percent(defaults["promo_rate"]), 0.25,
                format="%.2f", key="promo_rate",
            )
            promo_months = st.number_input(
                "Số tháng ưu đãi", 0, 60, defaults["promo_months"], 6, key="promo_months",
            )
            post_rate = st.number_input(
                "Lãi vay sau ưu đãi (%/năm)", 0.0, 30.0, percent(defaults["post_promo_rate"]),
                0.25, format="%.2f", key="post_rate",
            )
            dti = st.number_input(
                "Ngưỡng trả nợ / thu nhập (%)", 10.0, 100.0, percent(defaults["max_dti"]), 1.0,
                format="%.0f", key="dti",
                help="Khoản trả cao nhất mỗi tháng không được vượt mức này của thu nhập (DTI).",
            )
            savings_rate = st.number_input(
                "Lãi tiết kiệm (%/năm)", 0.0, 20.0, percent(defaults["annual_savings_rate"]), 0.1,
                format="%.1f", key="savings_rate",
                help="Lãi trên số dư tiết kiệm dương, tính mỗi tháng.",
            )
            fee_rate = st.number_input(
                "Lệ phí khi mua (% giá nhà)", 0.0, 10.0, percent(defaults["transaction_fee_ratio"]),
                0.1, format="%.1f", key="fee_rate",
                help="Tính trên giá nhà ở tháng mua. Mặc định 0,5% là lệ phí trước bạ.",
            )
            st.form_submit_button(
                "Về mặc định", on_click=reset_base_inputs, type="tertiary", key="reset_base"
            )

        with st.expander("Tùy chọn khoản vay"):
            down_label = st.radio(
                "Cách trả trước", list(DOWN_MODES), key="down_mode",
                help="Dùng hết tiền có: mọi khoản tiết kiệm (trừ phí và quỹ dự phòng) đều trả "
                "trước, nên khoản vay nhỏ nhất. Đúng tỷ lệ tối thiểu: luôn trả đúng tỷ lệ, "
                "phần còn lại vay.",
            )
            reserve = to_vnd(
                st.number_input("Quỹ dự phòng giữ lại (triệu)", min_value=0.0, value=0.0,
                                step=10.0, format="%.0f", key="reserve",
                                help="Tiền giữ lại sau khi mua, không dùng để trả trước."),
                "trieu",
            )
            method_label = st.radio(
                "Cách trả nợ", ["Trả góp đều", "Dư nợ giảm dần"], key="method",
                help="Dư nợ giảm dần: gốc trả đều, lãi tính trên dư nợ còn lại, "
                "nên tháng đầu trả nhiều nhất.",
            )
            rate_shift = st.slider(
                "Lãi sau ưu đãi tăng thêm (điểm %)", 0.0, 3.0, 0.0, 0.5, key="rate_shift",
                help="Kiểm tra sức chịu đựng: cộng thêm vào lãi sau ưu đãi của cả 3 kịch bản.",
            )
            buffer = to_vnd(
                st.number_input("Tiền dư tối thiểu mỗi tháng (triệu)", min_value=0.0, value=0.0,
                                step=1.0, format="%.1f", key="buffer",
                                help="Số tiền phải còn lại mỗi tháng sau chi tiêu và trả nợ."),
                "trieu",
            )
            years = st.slider("Số năm mô phỏng", 5, 50, 30, key="years")
        st.form_submit_button("Tính toán", type="primary", key="calc", width="stretch")

method = "annuity" if method_label == "Trả góp đều" else "declining"
down_mode = DOWN_MODES[down_label]
max_months = years * 12
base_values = (
    ("annual_salary_growth", from_percent(salary_growth)),
    ("annual_house_price_growth", from_percent(house_growth)),
    ("down_payment_ratio", from_percent(down_payment)),
    ("loan_term_months", int(term_years) * 12),
    ("promo_rate", from_percent(promo_rate)),
    ("promo_months", int(promo_months)),
    ("post_promo_rate", from_percent(post_rate)),
    ("max_dti", from_percent(dti)),
    ("annual_savings_rate", from_percent(savings_rate)),
    ("transaction_fee_ratio", from_percent(fee_rate)),
)
used_scenarios, changed = with_base_inputs(get_scenarios(), dict(base_values))
prices = scenario_prices(prediction, manual_price)
expense_growth_rate = from_percent(expense_growth)
results = simulate(
    prices, income, expense, savings, base_values, rate_shift, method, buffer, max_months,
    down_mode, reserve, expense_growth_rate,
)

# ---------------------------------------------------------------- Header and tabs
# Team plan U01: HUST header; U02: three areas (planning, data, model).
st.html(
    '<div class="hust"><div class="org">HUST · SOICT · IT4142E Khoa học dữ liệu</div>'
    '<div class="name">Housing Affordability for Fresh Graduates in Hanoi</div></div>'
)
plan_tab, data_tab, ml_tab = st.tabs(["Lập kế hoạch mua nhà", "Khám phá dữ liệu", "Mô hình & đánh giá"])

with plan_tab:
    # ---------------------------------------------------------------- Answer
    st.title("Khi nào mua được căn hộ?")
    big, sub = headline_parts(results, max_months)
    base_label = "Kịch bản cơ sở (giả định bạn chỉnh)" if changed else "Kịch bản cơ sở"
    st.html(
        f'<div class="answer"><div class="label">{base_label}</div>'
        f'<div class="big">{html.escape(big)}</div>'
        f'<div class="sub">{html.escape(sub)}</div></div>'
    )
    # Team plan F09: say plainly when money runs out instead of hiding it.
    if income <= expense:
        st.warning(
            "Thu nhập không lớn hơn chi tiêu nên không để dành được (trừ lãi tiết kiệm). "
            "Kết quả chỉ xét trong thời gian mô phỏng, không có nghĩa là không bao giờ mua được."
        )
    first_deficit = deficit_month(results)
    if first_deficit is not None:
        st.warning(
            f"Tiền tiết kiệm bị âm từ {format_months(first_deficit).lower()} (thâm hụt). "
            "App giữ số âm, chưa tính lãi vay tiêu dùng, và không coi số âm là tiền để mua nhà."
        )

    # ---------------------------------------------------------------- Price
    st.subheader("Giá căn hộ")
    price_columns = st.columns(3)
    if manual_price is None:
        for column, sid in zip(price_columns, SCENARIO_IDS):
            with column.container(border=True, key=f"card-price-{sid}"):
                st.metric(SCENARIO_LABELS[sid], format_vnd(prices[sid]), help=PRICE_HELP[sid])
        for warning in prediction["warnings"]:
            st.warning(warning)
        with st.expander(f"Sai số mô hình: trung bình {format_vnd(prediction['cv_mae_vnd'])}"):
            st.markdown(
                f"- Mô hình {prediction['model_version']}, dữ liệu {prediction['dataset_version']} "
                "(giá rao bán tháng 11/2026, không phải giá giao dịch).\n"
                f"- Sai số trung bình khi kiểm định chéo (CV MAE): "
                f"{format_vnd(prediction['cv_mae_vnd'])}.\n"
                f"- Sai số trên tập kiểm tra cũ: {format_vnd(prediction['retrospective_test_mae_vnd'])}"
                " (tập này đã dùng trước đó, không phải kiểm định độc lập).\n"
                "- Mức thấp/cao chỉ để phân tích kịch bản, không phải khoảng tin cậy."
            )
    else:
        with price_columns[0].container(border=True, key="card-price-manual"):
            st.metric("Giá bạn nhập", format_vnd(manual_price), help="Dùng cho cả 3 kịch bản.")

    # ---------------------------------------------------------------- Scenario cards
    st.subheader("Thời gian đến khi mua được")
    for column, sid in zip(st.columns(3), SCENARIO_IDS):
        milestones = results[sid]["result"]["milestones"]
        with column.container(border=True, key=f"card-{sid}"):
            st.markdown(f"**{SCENARIO_LABELS[sid]}**")
            loan_value = short_duration(milestones["affordable_loan"], max_months)
            # The full "Không đạt trong 30 năm" does not fit the card; the years go in the caption.
            st.metric(
                LOAN_MILESTONE_LABEL,
                "Không đạt" if loan_value.startswith("Không đạt") else loan_value,
                help=LOAN_HELP,
            )
            st.caption(
                f"Đủ trả trước: {short_duration(milestones['down_payment'], max_months)}  \n"
                f"Mua thẳng: {short_duration(milestones['cash'], max_months)}"
            )

    with st.expander("So sánh chi tiết 3 kịch bản"):
        st.table(comparison_frame(results))

    # ---------------------------------------------------------------- Districts (model price only)
    if manual_price is None:
        with st.expander("So sánh khu vực"):
            # Team request: 16 model predictions and simulations take a few seconds, so
            # they run only on request (not on every page load), and results computed
            # with other inputs are never shown.
            rooms = tuple(sorted(room_choices.items()))
            district_args = (
                area, rooms, district, ward, income, expense, savings, base_values,
                rate_shift, method, buffer, max_months, down_mode, reserve, expense_growth_rate,
            )
            if st.button("Tính so sánh khu vực", key="compare_districts"):
                st.session_state["district_args"] = district_args
            saved_args = st.session_state.get("district_args")
            if saved_args is None:
                st.caption("Bấm nút để tính cùng căn hộ ở các quận khác (mất vài giây).")
            elif saved_args != district_args:
                st.info("Thông số đã thay đổi. Bấm “Tính so sánh khu vực” để tính lại.")
            if saved_args == district_args:
                rows, skipped = compare_districts(*district_args)
                room_text = ", ".join(
                    f"{label} {room_choices[name] if room_choices[name] is not None else 'không rõ'}"
                    for name, label in (("bedrooms", "phòng ngủ"), ("bathrooms", "phòng tắm"))
                )
                st.caption(
                    f"Cùng căn {area:g} m² ({room_text}), kịch bản cơ sở. Mỗi quận dùng phường có "
                    "nhiều tin nhất trong dữ liệu mô hình; quận đang chọn dùng phường bạn chọn. "
                    "Thu nhập tối thiểu (DTI): thu nhập để khoản vay hôm nay (chỉ trả trước mức "
                    "tối thiểu) qua ngưỡng DTI; chưa xét tiền dư và hồ sơ vay."
                )
                points = district_chart_frame(rows, max_months)
                order = list(dict.fromkeys(points.sort_values("Thứ tự")["Quận/huyện"]))
                chosen = f"datum.value == {json.dumps(district, ensure_ascii=False)}"
                y = alt.Y(
                    "Quận/huyện:N", sort=order, title=None,
                    axis=alt.Axis(
                        labelOverlap=False,  # show every district name
                        labelFontWeight=alt.condition(chosen, alt.value("bold"), alt.value("normal")),
                        labelColor=alt.condition(chosen, alt.value("#09090b"), alt.value("#71717a")),
                    ),
                )
                span = (
                    alt.Chart(points)
                    .transform_pivot("Mốc", value="Năm", groupby=["Quận/huyện"])
                    .mark_rule(color="#d4d4d8", strokeWidth=3)
                    .encode(y=y, x=alt.X("Đủ trả trước:Q", title="Năm"), x2="Mua thẳng:Q")
                )
                milestone_color = alt.Color(
                    "Mốc:N", title=None,
                    scale=alt.Scale(domain=list(MILESTONE_COLORS), range=list(MILESTONE_COLORS.values())),
                    legend=alt.Legend(orient="bottom", labelLimit=0, columns=3),
                )
                tooltip = ["Quận/huyện", "Mốc", "Trạng thái", "Thời gian"]
                # Filled: reached. Empty ring at the horizon: not reached within the horizon.
                dots = (
                    alt.Chart(points[points["Đạt"]])
                    .mark_circle(size=90, opacity=1)
                    .encode(y=y, x=alt.X("Năm:Q", title="Năm"), color=milestone_color, tooltip=tooltip)
                )
                rings = (
                    alt.Chart(points[~points["Đạt"]])
                    .mark_point(size=90, filled=False, strokeWidth=2, opacity=1)
                    .encode(y=y, x=alt.X("Năm:Q", title="Năm"), color=milestone_color, tooltip=tooltip)
                )
                layers = span + dots if points["Đạt"].any() else span
                if not points["Đạt"].all():
                    layers = layers + rings
                st.altair_chart(layers.properties(height=28 * len(order)), width="stretch")
                st.caption(
                    f"Chấm đặc: đạt. Vòng rỗng ở mốc {years} năm: chưa đạt trong thời gian mô phỏng. "
                    "Không có chấm cam: đủ tiền mua thẳng trước khi khoản vay đạt điều kiện."
                )
                table = district_frame(rows, max_months)
                st.dataframe(table, hide_index=True, width="stretch", height=35 * (len(table) + 1) + 3)
                if skipped:
                    st.caption("Bỏ qua vì mô hình có ít dữ liệu: " + ", ".join(skipped) + ".")

    # ---------------------------------------------------------------- Charts per scenario
    st.subheader("Biểu đồ")
    for tab, sid in zip(st.tabs([SCENARIO_LABELS[sid] for sid in SCENARIO_IDS]), SCENARIO_IDS):
        item = results[sid]
        loan = item["result"]["loan"]
        with tab:
            kpis = loan_kpis(item)
            if kpis:
                with st.container(border=True, key=f"card-loan-{sid}"):
                    st.markdown(f"**Khoản vay khi {LOAN_MILESTONE_LABEL.lower()}**")
                    # A compact grid: st.metric cuts long values such as "10 năm 11 tháng".
                    cells = "".join(
                        f'<div><div class="k">{html.escape(label)}</div>'
                        f'<div class="v">{html.escape(value)}</div></div>'
                        for label, value in kpis
                    )
                    st.html(f'<div class="kpis">{cells}</div>')
            else:
                st.info(loan_gap_text(item, max_months))
            left, right = st.columns(2)
            with left.container(border=True, key=f"chart-savings-{sid}"):
                st.markdown("**Tiền tiết kiệm và số tiền cần có**")
                line_colors = {"Tiết kiệm": SCENARIO_COLORS[sid], **TARGET_COLORS}
                chart = (
                    alt.Chart(savings_frame(item))
                    .mark_line(strokeWidth=2.5)
                    .encode(
                        x=alt.X("Năm:Q", title="Năm"),
                        y=alt.Y("Tỷ VND:Q", title="Tỷ VND"),
                        color=alt.Color(
                            "Đường:N", title=None,
                            scale=alt.Scale(
                                domain=list(line_colors), range=list(line_colors.values())
                            ),
                            legend=alt.Legend(orient="bottom", labelLimit=0, columns=2),
                        ),
                        strokeDash=alt.StrokeDash(
                            "Đường:N", legend=None,
                            scale=alt.Scale(domain=list(line_colors), range=[[1, 0], [6, 4], [2, 3]]),
                        ),
                    )
                )
                if loan:
                    # Dashed vertical line at the month the loan becomes affordable.
                    chart = chart + (
                        alt.Chart({"values": [{"Năm": loan["month"] / 12}]})
                        .mark_rule(strokeDash=[6, 4], color=SCENARIO_COLORS[sid])
                        .encode(x="Năm:Q")
                    )
                st.altair_chart(chart, width="stretch")
            with right.container(border=True, key=f"chart-income-{sid}"):
                st.markdown("**Thu nhập và khoản trả nợ mỗi tháng**")
                income_colors = {"Thu nhập": SCENARIO_COLORS[sid], **PAYMENT_COLORS}
                income_chart = (
                    alt.Chart(income_frame(item))
                    .mark_line(strokeWidth=2.5)
                    .encode(
                        x=alt.X("Năm:Q", title="Năm"),
                        y=alt.Y("Triệu VND:Q", title="Triệu VND"),
                        color=alt.Color(
                            "Đường:N", title=None,
                            scale=alt.Scale(
                                domain=list(income_colors), range=list(income_colors.values())
                            ),
                            legend=alt.Legend(orient="bottom", labelLimit=0, columns=2),
                        ),
                        strokeDash=alt.StrokeDash(
                            "Đường:N", legend=None,
                            scale=alt.Scale(
                                domain=list(income_colors),
                                range=[[1, 0], [6, 4], [4, 2], [2, 3]],
                            ),
                        ),
                    )
                )
                if loan:
                    income_chart = income_chart + (
                        alt.Chart({"values": [{"Năm": loan["month"] / 12}]})
                        .mark_rule(strokeDash=[6, 4], color=SCENARIO_COLORS[sid])
                        .encode(x="Năm:Q")
                    )
                st.altair_chart(income_chart, width="stretch")
            with st.container(border=True, key=f"chart-loan-{sid}"):
                st.markdown("**Trả nợ mỗi năm**")
                if loan:
                    yearly = yearly_schedule_frame(loan)
                    bars = (
                        alt.Chart(yearly.melt("Năm vay", ["Trả gốc", "Trả lãi"], "Loại", "VND"))
                        .transform_calculate(trieu="datum.VND / 1000000")
                        .mark_bar()
                        .encode(
                            x=alt.X("Năm vay:O"),
                            y=alt.Y("trieu:Q", title="Triệu VND", stack=True),
                            color=alt.Color(
                                "Loại:N", title=None,
                                scale=alt.Scale(
                                    domain=list(REPAYMENT_COLORS),
                                    range=list(REPAYMENT_COLORS.values()),
                                ),
                                legend=alt.Legend(orient="bottom", labelLimit=0, columns=2),
                            ),
                        )
                    )
                    st.altair_chart(bars, width="stretch")
                else:
                    st.caption("Không có khoản vay đạt điều kiện trong thời gian mô phỏng.")
            if loan:
                with st.expander(f"Bảng trả nợ theo năm (vay {format_vnd(loan['loan_amount'])})"):
                    st.dataframe(yearly, hide_index=True, width="stretch")

    # ---------------------------------------------------------------- Assumptions
    with st.expander("Giả định và nguồn số liệu"):
        if rate_shift:
            st.warning(f"Đang cộng thêm {rate_shift:g} điểm % vào lãi sau ưu đãi của cả 3 kịch bản.")
        st.dataframe(assumptions_frame(used_scenarios, changed), hide_index=True, width="stretch")
        st.markdown(
            "- Thu nhập, chi tiêu và mức tăng chi tiêu là số bạn nhập, giống nhau ở cả 3 kịch bản.\n"
            "- Khả năng trả nợ kiểm tra bằng thu nhập và chi tiêu ở tháng mua, khoản trả cao nhất "
            "của cả kỳ vay; chưa mô phỏng dòng tiền sau khi mua.\n"
            "- Lệ phí tính theo tỷ lệ trên giá nhà ở tháng mua; chưa tính các chi phí khác.\n"
            "- Chi tiết công thức: `src/simulation/README.md`."
        )
    st.caption(DISCLAIMER)

with data_tab:
    render_data_tab()

with ml_tab:
    render_ml_tab()
