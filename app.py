"""Dashboard: when can a fresh graduate afford an apartment in Hanoi?

Run from the repository root (PowerShell):
    $env:PYTHONUTF8=1
    .\\.venv\\Scripts\\python.exe -m streamlit run app.py

Look: shadcn/ui style (github.com/ObservedObserver/streamlit-shadcn-ui), set in
.streamlit/config.toml plus the few styles below. Explanations sit in (?) tooltips and
collapsed sections so the page shows mostly numbers.
"""

import html

import altair as alt
import streamlit as st

from src.simulation.dashboard import (
    SCENARIO_COLORS,
    assumptions_frame,
    comparison_frame,
    format_vnd,
    headline_parts,
    savings_frame,
    shift_post_promo_rate,
    short_duration,
    to_vnd,
    yearly_schedule_frame,
)
from src.simulation.scenarios import (
    SCENARIO_IDS,
    SCENARIO_LABELS,
    load_scenarios,
    run_scenarios,
    scenario_prices,
)

st.set_page_config(page_title="Khi nào mua được nhà?", page_icon="🏠", layout="wide")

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
</style>"""
)

TARGET_COLORS = {"Cần trả trước": "#a1a1aa", "Cần mua thẳng": "#52525b"}
REPAYMENT_COLORS = {"Trả gốc": "#009689", "Trả lãi": "#f54900"}
PRICE_HELP = {
    "conservative": "Mức cao của mô hình, dùng cho kịch bản thận trọng.",
    "base": "Giá mô hình dự đoán, dùng cho kịch bản cơ sở.",
    "optimistic": "Mức thấp của mô hình, dùng cho kịch bản lạc quan.",
}
LOAN_HELP = (
    "Lúc đủ tiền trả trước và khoản trả góp cao nhất không vượt ngưỡng nợ/thu nhập. "
    "'Không' nghĩa là đủ tiền mua thẳng trước khi trả nổi khoản vay."
)


@st.cache_resource
def get_model():
    """Load the M5-v2 model once (README_ML_FINAL.md, M6 integration contract)."""
    from src.modeling_v2.predict import load_bundle

    return load_bundle()


@st.cache_data
def get_scenarios():
    return load_scenarios()


@st.cache_data
def simulate(prices, income, expense, savings, rate_shift, method, buffer, max_months):
    scenarios = shift_post_promo_rate(get_scenarios(), rate_shift)
    return run_scenarios(
        prices,
        income,
        expense,
        savings,
        scenarios,
        repayment_method=method,
        min_monthly_buffer=buffer,
        max_months=max_months,
    )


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
    savings = to_vnd(
        st.number_input("Tiền tiết kiệm hiện có (triệu)", min_value=0.0, value=200.0,
                        step=10.0, format="%.0f", key="savings"),
        "trieu",
    )

    with st.expander("Tùy chọn khoản vay"):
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

method = "annuity" if method_label == "Trả góp đều" else "declining"
max_months = years * 12
prices = scenario_prices(prediction, manual_price)
results = simulate(prices, income, expense, savings, rate_shift, method, buffer, max_months)

# ---------------------------------------------------------------- Answer
st.title("Khi nào mua được căn hộ?")
big, sub = headline_parts(results, max_months)
st.html(
    '<div class="answer"><div class="label">Kịch bản cơ sở</div>'
    f'<div class="big">{html.escape(big)}</div>'
    f'<div class="sub">{html.escape(sub)}</div></div>'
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
        st.metric(
            "Vay được và trả nổi",
            short_duration(milestones["affordable_loan"], max_months),
            help=LOAN_HELP,
        )
        st.caption(
            f"Đủ trả trước: {short_duration(milestones['down_payment'], max_months)}  \n"
            f"Mua thẳng: {short_duration(milestones['cash'], max_months)}"
        )

with st.expander("So sánh chi tiết 3 kịch bản"):
    st.table(comparison_frame(results))

# ---------------------------------------------------------------- Charts per scenario
st.subheader("Biểu đồ")
for tab, sid in zip(st.tabs([SCENARIO_LABELS[sid] for sid in SCENARIO_IDS]), SCENARIO_IDS):
    item = results[sid]
    loan = item["result"]["loan"]
    with tab:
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
                        legend=alt.Legend(orient="bottom"),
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
        with right.container(border=True, key=f"chart-loan-{sid}"):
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
                            legend=alt.Legend(orient="bottom"),
                        ),
                    )
                )
                st.altair_chart(bars, width="stretch")
            else:
                st.caption("Không có khoản vay trả nổi trong thời gian mô phỏng.")
        if loan:
            with st.expander(f"Bảng trả nợ theo năm (vay {format_vnd(loan['loan_amount'])})"):
                st.dataframe(yearly, hide_index=True, width="stretch")

# ---------------------------------------------------------------- Assumptions
with st.expander("Giả định và nguồn số liệu"):
    if rate_shift:
        st.warning(f"Đang cộng thêm {rate_shift:g} điểm % vào lãi sau ưu đãi của cả 3 kịch bản.")
    st.dataframe(assumptions_frame(get_scenarios()), hide_index=True, width="stretch")
    st.markdown(
        "- Thu nhập và chi tiêu giữ nguyên giữa 3 kịch bản; chi tiêu chưa tính lạm phát.\n"
        "- Khả năng trả nợ kiểm tra bằng thu nhập ở tháng mua, khoản trả cao nhất của cả kỳ vay.\n"
        "- Lệ phí trước bạ 0,5% tính trên giá lúc bắt đầu; chưa tính các chi phí khác.\n"
        "- Chi tiết công thức: `src/simulation/README.md`."
    )
st.caption("Ước tính theo giả định, không phải cam kết cho vay của ngân hàng.")
