"""Dashboard: when can a fresh graduate afford an apartment in Hanoi?

Run from the repository root (PowerShell):
    $env:PYTHONUTF8=1
    .\\.venv\\Scripts\\python.exe -m streamlit run app.py

HUST course dashboard. Calculations stay in src/simulation.
"""

import html
import json
from decimal import Decimal

import altair as alt
import pandas as pd
import streamlit as st

from src.simulation.dashboard import (
    SCENARIO_COLORS,
    SCENARIO_LABELS,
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
    load_scenarios,
    run_scenarios,
    scenario_prices,
)

st.set_page_config(page_title="Hanoi housing | Home affordability", page_icon=":material/apartment:", layout="wide")


st.html("""
<style>
[data-testid="stMainBlockContainer"]{max-width:1240px;padding:3.75rem 3vw 2rem}
[data-testid="stSidebar"]{border-right:1px solid #dddcd6}
[data-testid="stSidebar"] h3{font-size:1.08rem;color:#92152a}
[data-testid="stTabs"] [data-baseweb="tab-list"]{gap:1.4rem;overflow-x:auto}
[data-testid="stTabs"] [data-baseweb="tab"] p{font-weight:600}
.mast{display:flex;align-items:center;gap:16px;border-top:4px solid #ac1830;
 padding:16px 0 10px;border-bottom:1px solid #dedbd6}
.wordmark{font:bold 1.35rem Georgia,serif;background:#a9162d;color:white;padding:13px 10px}
.mast strong,.estimate-value,.milestone-value{font-family:Georgia,'Times New Roman',serif}
.mast strong{font-size:clamp(1.35rem,2.4vw,2rem);line-height:1.2;display:block}
.mast small,.step{font-size:.7rem;letter-spacing:.1em;font-weight:700;color:#96172e}
.estimate-overview,.milestones,.budget{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));
 font-variant-numeric:tabular-nums;gap:1rem}
.estimate-overview{grid-template-columns:1fr 1.2fr;background:#192c43;color:white;
 padding:1.4rem;border-radius:6px 6px 0 0;border-bottom:3px solid #bd9148}
.estimate-overview>div+div{border-left:1px solid #54657a;padding-left:1.5rem}
.estimate-label,.kpis .k,.budget span{display:block;font-size:.84rem;color:#515e6d}
.estimate-overview .estimate-label{color:#e3eaf2}
.estimate-value{display:block;font-size:clamp(1.55rem,2.4vw,2.15rem);line-height:1.22;margin:.35rem 0}
.estimate-overview .estimate-note{font-size:.8rem;color:#d1dae4;margin:0}
.milestones{padding:1.15rem;background:#faf8f4;border:1px solid #e0dcd5;border-top:none;border-radius:0 0 6px 6px}
.milestone-value{font-size:1.22rem;font-weight:600;color:#192c43}
.budget{padding:.7rem 1.15rem;border-bottom:1px solid #dedbd6}
.budget b{display:block;font-size:.96rem}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:1rem}
.kpis .v{font-size:1.04rem;font-weight:600}
.site-footer{margin-top:2rem;border-top:1px solid #ddd;padding:1rem 0;font-size:.8rem;color:#545e6c}
@media(max-width:760px){
 [data-testid="stMainBlockContainer"]{padding:3.8rem 1rem 1rem}
 .mast{gap:10px}.wordmark{font-size:1rem}
 .estimate-overview,.milestones,.budget{grid-template-columns:1fr;gap:.8rem;padding:1rem}
 .estimate-overview>div+div{border:0;border-top:1px solid #54657a;padding: .75rem 0 0}
 .budget>div{display:flex;justify-content:space-between;flex-wrap:wrap}
 [data-testid="stTabs"] [data-baseweb="tab-list"]{gap:.7rem}
}
</style>""")

TARGET_COLORS = {"Down payment target": "#907036", "Cash purchase target": "#344965"}
PAYMENT_COLORS = {
    "DTI repayment ceiling": "#907036", "Budget repayment ceiling": "#08776e", "Payment if buying that month": "#99600e",
}
MILESTONE_COLORS = {
    "Down payment ready": "#907036", "Affordable mortgage": "#ab172e", "Cash purchase": "#08776e",
}
# Widget keys of the base-scenario inputs, cleared by the "Restore defaults" button.
BASE_KEYS = (
    "salary_growth", "house_growth", "down_payment", "term_years",
    "promo_rate", "promo_months", "post_rate", "dti", "savings_rate", "fee_rate",
)
REPAYMENT_COLORS = {"Principal": "#ab172e", "Interest": "#08776e"}
PRICE_HELP = {
    "conservative": "Higher model sensitivity price, used for the conservative scenario.",
    "base": "Model-estimated price, used for the base scenario.",
    "optimistic": "Lower model sensitivity price, used for the optimistic scenario.",
}
LOAN_HELP = (
    "First month with enough savings for the minimum down payment, a peak repayment within the "
    "debt-to-income limit (DTI), and enough money left after expenses. This is a simulation, "
    "not a bank approval. 'Cash purchase first' means the cash target is reached before "
    "the mortgage repayment criteria are met."
)
DOWN_MODES = {"Use available savings (smallest loan)": "minimum", "Pay the minimum percentage": "fixed"}
DISCLAIMER = (
    "Estimates under stated assumptions, not financial advice or a lending commitment. DTI, buffers and "
    "interest schedules are simulated; borrower records, age, bank valuations, limits and credit "
    "approval are not assessed. Model prices are advertised asking prices, not transaction prices."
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


@st.cache_data(show_spinner="Comparing districts…")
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
            st.caption(f"Figure unavailable: {name}.")


def render_data_tab():
    """Team plan U02: EDA of Member 4, shown as delivered (not recomputed)."""
    st.subheader("Apartment prices and entry-level salaries")
    show_facts([
        ("Apartment listings collected", "15,723"),
        ("Apartment listings analysed", "11,051"),
        ("Median asking price", "6.40 billion VND"),
        ("Median price per m²", "75.71 million VND"),
        ("Job listings collected", "17,131"),
        ("Entry-level Hanoi jobs (0–12 months)", "4,348"),
        ("Comparable salary ranges", "3,204"),
        ("Median advertised salary", "13.5 million VND/month"),
    ])
    st.caption(
        "Prices are advertised asking prices, not transaction prices. Salary figures are advertised range midpoints; "
        "gross/net status is unknown, so they are not necessarily take-home pay."
    )
    st.caption("Batdongsan.com.vn and TopCV, November 2026. Original figures retain their source labels.")
    with st.expander("Housing prices", expanded=True):
        show_figures(HOUSING_FIGURES)
    with st.expander("Entry-level salaries"):
        show_figures(SALARY_FIGURES)


def render_ml_tab():
    """Team plan U02: M5 model and evaluation, read from metadata and result files."""
    st.subheader("How the price estimate is made")
    try:
        _, meta = get_model()
    except Exception as error:
        st.error(f"Could not load the price model ({error}).")
        return
    show_facts(model_facts(meta))
    st.caption(
        f"Dataset `{meta['dataset_version']}`; model target `{meta['target']}` multiplied by "
        f"floor area. Selected configuration: `{winner()}` (lowest development-set CV MAE). "
        "The holdout was previously reviewed: the v2 result on it is retrospective, "
        "not a new independent validation. Scope: asking prices from one collection snapshot."
    )
    st.markdown("**Compare with the initial model (RF v1)**")
    st.dataframe(model_comparison_frame(), hide_index=True, width="stretch")
    st.caption("RF v1: initial holdout evaluation. LightGBM v2: the same holdout, re-evaluated after model selection.")
    st.markdown("**Error by price band (same holdout)**")
    st.dataframe(price_band_frame(), hide_index=True, width="stretch")
    st.caption("Positive bias means overestimating the asking price. Listings below 3 billion VND are overestimated by about 0.36 billion VND on average.")
    with st.expander("Model inputs"):
        st.dataframe(
            pd.DataFrame(INPUT_SCHEMA, columns=["Field", "Meaning", "Notes"]),
            hide_index=True, width="stretch",
        )
    with st.expander("Configurations compared using cross-validation"):
        st.dataframe(cv_candidates_frame(), hide_index=True, width="stretch")


# ---------------------------------------------------------------- Header and navigation
st.html(
    '<header class="mast"><div class="wordmark">HUST</div>'
    '<div><small>SOICT &nbsp; / &nbsp; IT4142E &nbsp; · &nbsp; DATA SCIENCE</small>'
    '<strong>Hanoi Housing Affordability</strong></div>'
    '</header>'
)
plan_tab, data_tab, ml_tab = st.tabs(["Affordability", "Housing market", "Price model"])
# ---------------------------------------------------------------- Apartment and finance inputs
prediction = None
manual_price = None
with st.sidebar:
    st.subheader("01   Apartment")
    price_mode = st.radio(
        "Apartment price", ["Predicted price", "Your price"], horizontal=True, key="price_mode",
        help="Estimate the asking price from location, area and room counts with the v2 model.",
        label_visibility="collapsed",
    )
    if price_mode == "Predicted price":
        try:
            model, meta = get_model()
        except Exception as error:  # missing package, hash mismatch, encoding...
            st.error(
                f"Could not load the price model ({error}). Choose 'Your price' instead. "
                "On Windows, set `$env:PYTHONUTF8=1` before starting the app."
            )
            model = meta = None
        if meta is not None:
            locations = meta["locations"]
            districts = sorted(locations)
            # Default: the reference apartment in README_ML_FINAL.md (Hà Đông, 70 m², 2/2).
            district = st.selectbox(
                "District", districts,
                index=districts.index("Hà Đông") if "Hà Đông" in districts else 0,
                key="district",
            )
            wards = sorted(locations[district])
            ward = st.selectbox(
                "Ward / area", wards,
                index=wards.index("Hà Đông mới") if "Hà Đông mới" in wards else 0,
                key="ward",
            )
            support = locations[district][ward]
            low, high = meta["area_range_m2"]
            area = st.number_input(
                "Area (m²)", min_value=float(low), max_value=float(high), value=70.0,
                step=1.0, format="%.0f", key="area",
                help=f"This area has {support['n']} listings, with areas of "
                f"{support['area_min']:g}–{support['area_max']:g} m².",
            )
            room_choices = {}
            room_columns = st.columns(2)
            for column, (name, label) in zip(
                room_columns, (("bedrooms", "Bedrooms"), ("bathrooms", "Bathrooms"))
            ):
                lo, hi = meta["room_ranges"][name]
                options = ["Unknown"] + list(range(int(lo), int(hi) + 1))
                choice = column.selectbox(label, options, index=options.index(2), key=name)
                room_choices[name] = None if choice == "Unknown" else choice
            try:
                from src.modeling_v2.predict import predict_price

                prediction = predict_price(
                    model, meta, area_m2=area, district_normalized=district,
                    ward_normalized=ward, **room_choices,
                )
            except ValueError as error:
                st.error(f"The model could not estimate this apartment ({error}). Choose 'Your price' instead.")
    if price_mode == "Your price" or prediction is None:
        price_ty = st.number_input(
            "Price (billion VND)", min_value=0.1, value=3.0, step=0.1, format="%.2f",
            key="manual_price",
        )
        manual_price = to_vnd(price_ty, "ty")

    # Team request: edit several values, then compute once ("Check affordability"). The
    # apartment inputs above stay outside the form so the ward list follows the district.
    finance = st.form("finance", border=False)
    with finance:
        st.subheader("02   Monthly budget")
        income = to_vnd(
            st.number_input("Monthly income (million VND)", min_value=0.0, value=25.0, step=0.5,
                            format="%.1f", key="income",
                            help="Monthly take-home income, rather than an advertised salary."),
            "trieu",
        )
        expense = to_vnd(
            st.number_input("Monthly expenses (million VND)", min_value=0.0, value=10.0, step=0.5,
                            format="%.1f", key="expense"),
            "trieu",
        )
        savings = to_vnd(
            st.number_input("Current savings (million VND)", min_value=0.0, value=200.0,
                            step=10.0, format="%.0f", key="savings"),
            "trieu",
        )

        st.caption("Use take-home income. The default is an illustrative household budget.")
        st.form_submit_button("Check affordability", type="primary", key="calc", width="stretch")
        st.subheader("03   Advanced settings")
        defaults = get_scenarios()["base"]["parameters"]
        with st.expander("Base scenario assumptions"):
            salary_growth = st.number_input(
                "Annual salary growth (%)", 0.0, 30.0, percent(defaults["annual_salary_growth"]),
                0.5, format="%.1f", key="salary_growth",
                help="Default 7%: midpoint of the projected 5–10% salary growth in 2027 (Robert Walters).",
            )
            house_growth = st.number_input(
                "Annual house price growth (%)", 0.0, 30.0,
                percent(defaults["annual_house_price_growth"]), 0.5, format="%.1f",
                key="house_growth", help="The default 5% is a project assumption.",
            )
            down_payment = st.number_input(
                "Minimum down payment (%)", 10.0, 100.0, percent(defaults["down_payment_ratio"]),
                5.0, format="%.0f", key="down_payment",
                help="Minimum share of the house price paid from your savings; the rest may be borrowed.",
            )
            term_years = st.number_input(
                "Loan term (years)", 1, 35, defaults["loan_term_months"] // 12, 1,
                key="term_years",
            )
            promo_rate = st.number_input(
                "Promotional loan rate (%/year)", 0.0, 30.0, percent(defaults["promo_rate"]), 0.25,
                format="%.2f", key="promo_rate",
            )
            promo_months = st.number_input(
                "Promotional period (months)", 0, 60, defaults["promo_months"], 6, key="promo_months",
            )
            post_rate = st.number_input(
                "Post-promotion loan rate (%/year)", 0.0, 30.0, percent(defaults["post_promo_rate"]),
                0.25, format="%.2f", key="post_rate",
            )
            dti = st.number_input(
                "Maximum debt-to-income ratio (%)", 10.0, 100.0, percent(defaults["max_dti"]), 1.0,
                format="%.0f", key="dti",
                help="The peak monthly repayment must stay within this share of monthly income (DTI).",
            )
            savings_rate = st.number_input(
                "Savings interest (%/year)", 0.0, 20.0, percent(defaults["annual_savings_rate"]), 0.1,
                format="%.1f", key="savings_rate",
                help="Interest on positive savings balances, credited monthly.",
            )
            fee_rate = st.number_input(
                "Purchase fee (% of house price)", 0.0, 10.0, percent(defaults["transaction_fee_ratio"]),
                0.1, format="%.1f", key="fee_rate",
                help="Applied to the house price in the purchase month. Default 0.5% represents the registration fee.",
            )
            st.form_submit_button(
                "Restore defaults", on_click=reset_base_inputs, type="tertiary", key="reset_base"
            )

        with st.expander("Simulation and loan options"):
            expense_growth = st.number_input(
                "Annual expense growth (%)", min_value=0.0, max_value=20.0, value=0.0, step=0.5,
                format="%.1f", key="expense_growth",
                help="For example, inflation. Default 0 keeps expenses fixed. Updated every 12 months, "
                "like salary; applies to all three scenarios.",
            )
            down_label = st.radio(
                "Down payment approach", list(DOWN_MODES), key="down_mode",
                help="Use available savings: savings after fees and the cash reserve go towards the down "
                "payment to minimise borrowing. Minimum percentage: pay exactly the specified share, "
                "then borrow the rest.",
            )
            reserve = to_vnd(
                st.number_input("Cash reserve to keep (million VND)", min_value=0.0, value=0.0,
                                step=10.0, format="%.0f", key="reserve",
                                help="Savings kept after purchase, excluded from both the down payment and cash purchase budget."),
                "trieu",
            )
            method_label = st.radio(
                "Repayment method", ["Annuity", "Equal principal"], key="method",
                help="Equal principal: principal is repaid evenly; interest is charged on the remaining balance, "
                "so the first month has the highest payment.",
            )
            rate_shift = st.slider(
                "Post-promotion rate stress (percentage points)", 0.0, 3.0, 0.0, 0.5, key="rate_shift",
                help="Add this increase to the post-promotion rate in all three scenarios.",
            )
            buffer = to_vnd(
                st.number_input("Minimum monthly buffer (million VND)", min_value=0.0, value=0.0,
                                step=1.0, format="%.1f", key="buffer",
                                help="Money that must remain each month after living costs and loan repayments."),
                "trieu",
            )
            years = st.slider("Simulation horizon (years)", 5, 50, 30, key="years")
        st.caption("Both buttons apply all budget and advanced settings.")
        st.form_submit_button("Apply all settings", type="secondary", key="apply_advanced", width="stretch")

method = "annuity" if method_label == "Annuity" else "declining"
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

with plan_tab:
    location = f"{area:g} m² · {district} · {ward}" if manual_price is None else "Manual price"
    st.caption(f"{location}  ·  {years}-year horizon  ·  Edit inputs in the sidebar and select Check affordability.")
    selected_sid = st.segmented_control(
        "Financial scenario", SCENARIO_IDS, default="base", key="selected_scenario",
        format_func=SCENARIO_LABELS.get, required=True,
        help="Applies to the estimate, mortgage details and charts below. "
        "Edits to Base scenario assumptions affect only Base.",
    )
    selected = results[selected_sid]
    milestones = selected["result"]["milestones"]
    big, sub = headline_parts({"base": selected}, max_months)
    if milestones["affordable_loan"]["month"] is not None:
        answer_label = "Affordable mortgage in"
    elif milestones["cash"]["month"] is not None:
        answer_label = "Full cash purchase in"
    else:
        answer_label = "Purchase options"
    price_label = "Estimated apartment price" if manual_price is None else "Your apartment price"
    st.html(
        '<div class="estimate-overview" aria-live="polite">'
        f'<div><span class="estimate-label">{price_label}</span>'
        f'<strong class="estimate-value">{html.escape(format_vnd(prices[selected_sid]))}</strong>'
        f'<p class="estimate-note">{html.escape(PRICE_HELP[selected_sid]) if manual_price is None else "Same price across all scenarios."}</p></div>'
        f'<div><span class="estimate-label">{answer_label}</span>'
        f'<strong class="estimate-value">{html.escape(big)}</strong>'
        f'<p class="estimate-note">{html.escape(sub)}</p></div></div>'
    )
    cells = "".join(
        f'<div class="milestone-item"><span class="step">{art}</span>'
        f'<div><span class="estimate-label">{label}</span>'
        f'<span class="milestone-value">{html.escape(short_duration(milestones[key], max_months))}</span></div></div>'
        for label, key, art in (("Down payment ready", "down_payment", "01"),
                                ("Affordable mortgage", "affordable_loan", "02"),
                                ("Full cash purchase", "cash", "03"))
    )
    balance = income - expense
    share = f"{100 * balance / income:.1f}%" if income else "N/A"
    st.html(f'<div class="milestones" aria-live="polite">{cells}</div>'
            f'<div class="budget"><div><span>Current savings</span><b>{format_vnd(savings)}</b></div>'
            f'<div><span>Monthly balance</span><b>{format_vnd(balance)}</b></div>'
            f'<div><span>Share of income saved</span><b>{share}</b></div></div>')
    st.caption("Mortgage and cash are alternative paths. Dates depend on the selected assumptions.")
    if changed and selected_sid == "base":
        st.caption("The base scenario uses your edited assumptions.")
    if income <= expense:
        st.warning(
            "Income does not exceed expenses, leaving no savings from salary (before savings interest). "
            "Results cover the selected horizon; a missed milestone does not mean buying is never possible."
        )
    first_deficit = deficit_month({selected_sid: selected})
    if first_deficit is not None:
        st.warning(
            f"Savings become negative from {format_months(first_deficit).lower()} "
            f"in the {SCENARIO_LABELS[selected_sid]} scenario (a deficit). "
            "Negative balances are retained, exclude consumer loan interest, and cannot fund a purchase."
        )
    if manual_price is None:
        for warning in prediction["warnings"]:
            st.warning(warning)
        with st.expander(f"Model MAE: {format_vnd(prediction['cv_mae_vnd'])}"):
            st.markdown(
                f"- Model {prediction['model_version']}, dataset {prediction['dataset_version']} "
                "(November 2026 asking prices, not transaction prices).\n"
                f"- Cross-validation mean absolute error (CV MAE): {format_vnd(prediction['cv_mae_vnd'])}.\n"
                f"- Retrospective holdout MAE: {format_vnd(prediction['retrospective_test_mae_vnd'])} "
                "(previously reviewed data, not a new independent validation).\n"
                "- Low/high prices are sensitivity cases, not calibrated prediction intervals."
            )
    st.html('<div id="scenario-details"></div>')
    with st.expander("Compare all three scenarios"):
        comparison = comparison_frame(results)
        st.dataframe(comparison, width="stretch", height=435)
        st.download_button("Download comparison (CSV)", comparison.to_csv().encode("utf-8-sig"),
                           "hanoi-scenarios.csv", "text/csv")

    # ---------------------------------------------------------------- Details for the selected scenario
    st.html('<div id="loan-schedule"></div>')
    st.subheader(f"Financial timeline — {SCENARIO_LABELS[selected_sid]}")
    item = selected
    sid = selected_sid
    loan = item["result"]["loan"]
    kpis = loan_kpis(item)
    if kpis:
        with st.container(border=True, key=f"card-loan-{sid}"):
            st.markdown(f"**Mortgage details — {SCENARIO_LABELS[sid]}**")
            # A compact grid allows long duration and money values to wrap.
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
        st.markdown("**Savings and purchase targets**")
        line_colors = {"Savings": SCENARIO_COLORS[sid], **TARGET_COLORS}
        chart = (
            alt.Chart(savings_frame(item))
            .mark_line(strokeWidth=2.5)
            .encode(
                x=alt.X("Year:Q", title="Years from today"),
                y=alt.Y("Billion VND:Q", title="Billion VND"),
                color=alt.Color(
                    "Series:N", title=None,
                    scale=alt.Scale(
                        domain=list(line_colors), range=list(line_colors.values())
                    ),
                    legend=alt.Legend(orient="bottom", labelLimit=0, columns=2),
                ),
                strokeDash=alt.StrokeDash(
                    "Series:N", legend=None,
                    scale=alt.Scale(domain=list(line_colors), range=[[1, 0], [6, 4], [2, 3]]),
                ),
            )
        )
        if loan:
            # Dashed vertical line at the month the loan becomes affordable.
            chart = chart + (
                alt.Chart({"values": [{"Year": loan["month"] / 12}]})
                .mark_rule(strokeDash=[6, 4], color=SCENARIO_COLORS[sid])
                .encode(x="Year:Q")
            )
        st.altair_chart(chart, width="stretch")
    with right.container(border=True, key=f"chart-income-{sid}"):
        st.markdown("**Income and monthly repayments**")
        income_colors = {"Income": "#ab172e", **PAYMENT_COLORS}
        income_chart = (
            alt.Chart(income_frame(item))
            .mark_line(strokeWidth=2.5)
            .encode(
                x=alt.X("Year:Q", title="Years from today"),
                y=alt.Y("Million VND:Q", title="Million VND"),
                color=alt.Color(
                    "Series:N", title=None,
                    scale=alt.Scale(
                        domain=list(income_colors), range=list(income_colors.values())
                    ),
                    legend=alt.Legend(orient="bottom", labelLimit=0, columns=2),
                ),
                strokeDash=alt.StrokeDash(
                    "Series:N", legend=None,
                    scale=alt.Scale(
                        domain=list(income_colors),
                        range=[[1, 0], [6, 4], [4, 2], [2, 3]],
                    ),
                ),
            )
        )
        if loan:
            income_chart = income_chart + (
                alt.Chart({"values": [{"Year": loan["month"] / 12}]})
                .mark_rule(strokeDash=[6, 4], color=SCENARIO_COLORS[sid])
                .encode(x="Year:Q")
            )
        st.altair_chart(income_chart, width="stretch")
    if loan:
        with st.container(border=True, key=f"chart-loan-{sid}"):
            st.markdown("**Yearly loan repayments**")
            yearly = yearly_schedule_frame(loan)
            bars = (
                alt.Chart(yearly.melt("Loan year", ["Principal", "Interest"], "Type", "VND"))
                .transform_calculate(trieu="datum.VND / 1000000")
                .mark_bar()
                .encode(
                    x=alt.X("Loan year:O"),
                    y=alt.Y("trieu:Q", title="Million VND", stack=True),
                    color=alt.Color(
                        "Type:N", title=None,
                        scale=alt.Scale(
                            domain=list(REPAYMENT_COLORS),
                            range=list(REPAYMENT_COLORS.values()),
                        ),
                        legend=alt.Legend(orient="bottom", labelLimit=0, columns=2),
                    ),
                )
            )
            st.altair_chart(bars, width="stretch")
        with st.expander(f"Yearly repayment schedule (loan {format_vnd(loan['loan_amount'])})"):
            st.dataframe(yearly, hide_index=True, width="stretch")

    # ---------------------------------------------------------------- Districts (model price only)
    if manual_price is None:
        with st.expander("Compare districts"):
            st.caption("This comparison uses the Base scenario for every district.")
            # Team request: 16 model predictions and simulations take a few seconds, so
            # they run only on request (not on every page load), and results computed
            # with other inputs are never shown.
            rooms = tuple(sorted(room_choices.items()))
            district_args = (
                area, rooms, district, ward, income, expense, savings, base_values,
                rate_shift, method, buffer, max_months, down_mode, reserve, expense_growth_rate,
            )
            if st.button("Calculate district comparison", key="compare_districts"):
                st.session_state["district_args"] = district_args
            saved_args = st.session_state.get("district_args")
            if saved_args is None:
                st.caption("Compare the same apartment across districts. This takes a few seconds.")
            elif saved_args != district_args:
                st.info("Inputs have changed. Select 'Calculate district comparison' to refresh the results.")
            if saved_args == district_args:
                rows, skipped = compare_districts(*district_args)
                room_text = ", ".join(
                    f"{label} {room_choices[name] if room_choices[name] is not None else 'unknown'}"
                    for name, label in (("bedrooms", "bedrooms"), ("bathrooms", "bathrooms"))
                )
                st.caption(
                    f"Same {area:g} m² ({room_text}), base scenario. Each district uses the ward with the "
                    "most listings in the model data; your district uses your selected ward. "
                    "Minimum income (DTI): income needed for a mortgage today with only the minimum "
                    "down payment to meet the DTI limit; buffers and borrower eligibility are not assessed."
                )
                points = district_chart_frame(rows, max_months)
                order = list(dict.fromkeys(points.sort_values("Order")["District"]))
                chosen = f"datum.value == {json.dumps(district, ensure_ascii=False)}"
                y = alt.Y(
                    "District:N", sort=order, title=None,
                    axis=alt.Axis(
                        labelOverlap=False,  # show every district name
                        labelFontWeight=alt.condition(chosen, alt.value("bold"), alt.value("normal")),
                        labelColor=alt.condition(chosen, alt.value("#192c43"), alt.value("#565f6a")),
                    ),
                )
                span = (
                    alt.Chart(points)
                    .transform_pivot("Milestone", value="Year", groupby=["District"])
                    .mark_rule(color="#d4d4d8", strokeWidth=3)
                    .encode(y=y, x=alt.X("Down payment ready:Q", title="Year"), x2="Cash purchase:Q")
                )
                milestone_color = alt.Color(
                    "Milestone:N", title=None,
                    scale=alt.Scale(domain=list(MILESTONE_COLORS), range=list(MILESTONE_COLORS.values())),
                    legend=alt.Legend(orient="bottom", labelLimit=0, columns=3),
                )
                tooltip = ["District", "Milestone", "Status", "Time"]
                # Filled: reached. Empty ring at the horizon: not reached within the horizon.
                dots = (
                    alt.Chart(points[points["Reached"]])
                    .mark_circle(size=90, opacity=1)
                    .encode(y=y, x=alt.X("Year:Q", title="Year"), color=milestone_color, tooltip=tooltip)
                )
                rings = (
                    alt.Chart(points[~points["Reached"]])
                    .mark_point(size=90, filled=False, strokeWidth=2, opacity=1)
                    .encode(y=y, x=alt.X("Year:Q", title="Year"), color=milestone_color, tooltip=tooltip)
                )
                layers = span + dots if points["Reached"].any() else span
                if not points["Reached"].all():
                    layers = layers + rings
                st.altair_chart(layers.properties(height=28 * len(order)), width="stretch")
                st.caption(
                    f"Filled dot: reached. Hollow dot at {years} years: not reached within the simulation horizon. "
                    "No mortgage dot: cash purchase is possible before the mortgage criteria are met."
                )
                table = district_frame(rows, max_months)
                st.dataframe(table, hide_index=True, width="stretch", height=35 * (len(table) + 1) + 3)
                if skipped:
                    st.caption("Skipped due to limited model support: " + ", ".join(skipped) + ".")

    # ---------------------------------------------------------------- Assumptions
    st.html('<div id="assumptions"></div>')
    with st.expander("Assumptions and sources"):
        st.write(LOAN_HELP)
        st.caption("Both purchase options keep the cash reserve and cover the purchase fee. "
                   "Source notes retain their original language.")
        if rate_shift:
            st.warning(f"Adding {rate_shift:g} percentage points to post-promotion rates in all three scenarios.")
        st.dataframe(assumptions_frame(used_scenarios, changed, rate_shift), hide_index=True, width="stretch")
        st.markdown(
            "- Income, expenses and expense growth use your inputs across all three scenarios.\n"
            "- Affordability uses income and expenses in the purchase month and the peak repayment "
            "over the loan term; cash flow after purchase is not simulated.\n"
            "- Fees are a share of the price in the purchase month; other costs are excluded.\n"
            "- Method and formula details: `src/simulation/README.md`."
        )
    st.caption(DISCLAIMER)


with data_tab:
    render_data_tab()

with ml_tab:
    render_ml_tab()

st.html(
    '<footer class="site-footer">Housing affordability for fresh graduates in Hanoi · HUST · SOICT'
    ' · IT4142E · Student project</footer>'
)
