# Financial Simulation & Dashboard

**Housing Affordability for Fresh Graduates in Hanoi**  
IT4142E · Member 6 — Financial Simulation & Dashboard  
Price model: M5-v2 LightGBM, dataset `dq-release-2026-12-03-v1` · Scenarios: `config/simulation_scenarios.csv` · Code: branch `feature/cash-purchase-simulator`

## 1. Question and scope

This module answers two research questions of the Project Description (§1.2, translated):

- **RQ4.** Given take-home pay, expenses, current savings and stated growth assumptions, how long does it take to save enough for a cash purchase or for the down payment? (Sections 4.1–4.4)
- **RQ5.** How do the results change when the district, salary growth, house price growth, interest rate, down payment ratio and spending are adjusted? (Sections 4.5–4.6)

In practice: given an apartment price, a take-home income, monthly expenses and current savings, how long until a person can (1) pay the minimum down payment, (2) buy with a loan that passes a simulated repayment test, and (3) buy with cash, under three scenarios? Results are calculations under stated assumptions, not forecasts and not loan approvals.

| Input | Source |
| --- | --- |
| Apartment price | M5-v2 `predict_price` (district, ward, area, rooms), or typed by the user |
| Take-home income, expenses, savings | The user. Advertised TopCV salaries are not take-home pay and are not filled in automatically. |
| Growth, interest, down payment, term, DTI, fee | `config/simulation_scenarios.csv` (3 scenarios, each value marked observed or assumed, with source and date). The base scenario's values can also be typed in the app. |

## 2. Method

One step is one month; month 0 is today. Money is integer VND, rounded to 1 VND with `Decimal` and ROUND_HALF_UP.

| Quantity | Rule | Note |
| --- | --- | --- |
| Savings | S(t) = S(t−1) × (1 + r_s/12) + I(t) − E(t) | Interest only on a positive balance; a negative balance (deficit) is kept, with no consumer-loan interest |
| Income | I(t) = I(1) × (1 + g_I)^⌊(t−1)/12⌋ | Raise once a year (months 13, 25, …) |
| Expenses | E(t) = E(1) × (1 + g_E)^⌊(t−1)/12⌋ | Same yearly step as income; g_E is typed by the user, default 0 (constant expenses) |
| House price | P(t) = P(0) × (1 + g_h)^(t/12) | Grows every month |
| Fee | F(t) = f × P(t), f = 0.5% | Registration fee only, on the price of the purchase month |
| Loan payment | A = L × r / [1 − (1 + r)^(−n)], r = annual rate / 12; A = L / n if r = 0 | Recomputed on the remaining balance and term when the promotional rate ends |

Each milestone is the first month that satisfies:

Let A(t) = max(0, S(t) − F − R) be the money available for the down payment, where R is an optional reserve kept after the purchase (default 0) and d is the **minimum** down payment ratio.

1. **Down payment:** A(t) ≥ d × P(t).
2. **Loan passes the simulated repayment test:** the down payment is reached; the actual down payment is D = min(P(t), A(t)), so all available savings go in and the loan L = P(t) − D is as small as possible; the **highest** payment of L over the whole loan (after the promotion ends) ≤ DTI × I(t); and I(t) − E(t) − highest payment ≥ a buffer (default 0). Only income and expenses at the purchase month count (month 0: today's values), not future changes; cash flow after the purchase is not simulated. A fixed mode (D = d × P(t), the rule of the first version) is kept as an option.
3. **Cash:** S(t) ≥ P(t) + F + R. The reserve stays in savings and earns interest
   before the purchase; it remains available after paying the price and fee.

A milestone not met within the horizon (30 years in the app) is reported as not reached within that horizon, not as "never". If cash is possible before or in the same month as a loan that passes the test, no loan is simulated and the loan milestone is `cash_first` (shown as "cash first"); a loan of 0 is therefore never reported as a loan. The repayment test is a check under the stated assumptions (DTI, buffer, rate schedule); it does not consider documents, age, bank valuation, loan limits or credit approval. A declining-balance method (equal principal, interest on the remaining balance) is also available. With all optional rates set to 0, the savings rule reduces to the team plan's S(t+1) = S(t) + I − E. The first version charged the fee on the starting price, F = 0.5% × P(0); with f = 0 or no price growth both rules give the same results.

**Scenario prices.** From M5-v2: conservative uses `sensitivity_high_vnd`, base `price_vnd`, optimistic `sensitivity_low_vnd`. These come from development error ratios and are not prediction intervals (`README_ML_FINAL.md`). The app shows CV MAE (1.25 billion VND) separately from the retrospective test MAE (1.27 billion VND).

## 3. Scenarios

| Parameter | Conservative | Base | Optimistic | Basis |
| --- | ---: | ---: | ---: | --- |
| Model price used | high | middle | low | M5-v2 sensitivity |
| Salary growth / year | 3% | 7% | 10% | Assumed: Navigos 2025 survey; Robert Walters 2027 (5–10%) |
| House price growth / year | 10% | 5% | 2% | Assumed: Biggee (Hanoi +11.6% in 9 months of 2025); Báo Đầu tư 2026 outlook |
| Savings rate / year | 5.4% | 6.5% | 7.0% | 5.4% and 7.0% observed (12-month online deposits, Nov 2026); 6.5% assumed |
| Down payment | 40% | 30% | 20% | Assumed from bank products in `mortgage_products.docx` (M2) |
| Loan term | 25 years | 25 years | 25 years | Assumed: HSBC maximum term |
| Loan rate | 9.0% → 11.5% | 6.5% → 10.75% | 6.5% → 9.0% | First 12 months observed (Vietcombank/BIDV, HSBC); later rates assumed |
| Max DTI | 36% | 43% | 50% | Assumed: VPBank guidance (36%, 43%); Tiền Phong (50%) |
| Registration fee (of the price at purchase) | 0.5% | 0.5% | 0.5% | Observed: Decree 10/2022/NĐ-CP, Art. 8 |
| Expense growth / year | user input | user input | user input | Default 0; the same typed value in all three scenarios |

Full sources, dates and URLs are in the CSV. No State Bank DTI cap for personal home loans was found, so DTI is a bank-guidance assumption. It is unclear whether HSBC's 10.75% reference rate already includes its 0.75-point margin.

## 4. Results

### 4.1. Income needed with only the minimum down payment

If only the minimum down payment is paid, the highest monthly payment under each scenario's loan terms is a fixed share of the house price, so the DTI test becomes a price-to-income limit: **P(t) ≤ k × I(t)**. Savings above the minimum lower the loan and therefore the income needed (Section 4.2).

| | Conservative | Base | Optimistic |
| --- | ---: | ---: | ---: |
| Loan share of price | 60% | 70% | 80% |
| Highest payment per 1 billion VND borrowed | 10.13 million | 9.54 million | 8.35 million |
| Highest vs first payment | +21% | +41% | +24% |
| Price limit k (price ≤ k × monthly income) | ≈ 59 | ≈ 64 | ≈ 75 |

In the base scenario, a 4.22-billion-VND apartment needs a take-home income of about **65.6 million VND/month** at the purchase month when only the 30% minimum is paid, and a 6.40-billion apartment (M4's median advertised price) about 99.4 million. For comparison, M4 reports a median advertised entry-level salary midpoint of 13.5 million VND/month, whose gross/net basis is unknown. The limit ignores the buffer and assumes the minimum down payment is already saved.

### 4.2. Reference apartment

Hà Đông, ward "Hà Đông mới", 70 m², 2 bedrooms, 2 bathrooms (the reference input in `README_ML_FINAL.md` and the app default). Illustrative finances: take-home income 25 million, expenses 10 million, savings 200 million VND.

| Milestone | Conservative (5.32 bn) | Base (4.22 bn) | Optimistic (3.41 bn) |
| --- | --- | --- | --- |
| Minimum down payment | not within 30 years | 5 years 3 months | 2 years 4 months |
| Loan passes the repayment test | not within 30 years | 10 years 11 months | 4 years 8 months |
| Cash | not within 30 years | 14 years 7 months | 8 years 9 months |

In the base case the loan passes at month 131: the price is then 7.19 billion, the fee 35.9 million, the down payment (all savings after the fee) 4.98 billion, the loan 2.21 billion, and the highest payment 21.1 million, or 42.9% of the 49.2-million income. In the optimistic case it passes at month 56: price 3.74 billion, down payment 1.56 billion, loan 2.18 billion, highest payment 18.2 million (49.7% of 36.6 million). With the first version's fixed down payment (exactly 30% or 20% of the price), the base loan never passed before cash and the optimistic loan passed only at 8 years 1 month.

### 4.3. Sensitivity to income

Same apartment, expenses 10 million, savings 200 million. 13.5 and 17.5 million are M4's median and Q3 advertised salary midpoints, used here only as illustrative take-home values.

| Income (million/month) | Base: down payment | Base: loan test | Base: cash | Optimistic: loan test | Optimistic: cash |
| ---: | --- | --- | --- | --- | --- |
| 13.5 | 11 y 8 m | 22 y 1 m | 25 y 5 m | 10 y 1 m | 14 y |
| 17.5 | 8 y 4 m | 16 y 10 m | 20 y 3 m | 7 y 6 m | 11 y 7 m |
| 25 | 5 y 3 m | 10 y 11 m | 14 y 7 m | 4 y 8 m | 8 y 9 m |
| 35 | 3 y 5 m | 6 y 8 m | 10 y 6 m | 2 y 4 m | 6 y 8 m |
| 50 | 2 y 3 m | 3 y 5 m | 7 y 4 m | 1 y 1 m | 4 y 11 m |

In the conservative scenario no loan and no cash purchase is reached within 30 years at any of these incomes; the down payment is reached only at 35 million (13 y 2 m) and 50 million (5 y 8 m).

### 4.4. Typed price

A typed price of 3 billion VND, income 50 million, expenses 15 million, savings 200 million:

| Milestone | Conservative | Base | Optimistic |
| --- | --- | --- | --- |
| Minimum down payment | 2 years 11 months | 1 year 9 months | 1 year |
| Loan passes the repayment test | 5 years | 1 year 9 months | 1 year |
| Cash | 13 years 7 months | 5 years 11 months | 4 years 10 months |

Base loan at month 21: price 3.27 billion, down payment 1.02 billion (all savings after the 16.3-million fee), loan 2.25 billion, first payment 15.2 million, highest payment 21.5 million (40.2% of a 53.5-million income).

### 4.5. One factor at a time (RQ5)

Starting point: the reference apartment (4.22 billion), the base scenario, income 25 million, expenses 10 million, savings 200 million. Each row changes one factor and keeps the rest. The last column is the income that passes the DTI test at today's price with only the minimum down payment: highest payment ÷ 43%.

| Factor (base value) | New value | Minimum down payment | Loan test | Cash | Income needed today (minimum down payment) |
| --- | --- | --- | --- | --- | ---: |
| Base case | — | 5 y 3 m | 10 y 11 m | 14 y 7 m | 65.6 million |
| Salary growth (7%) | 3% | 5 y 10 m | 16 y 3 m | 20 y | 65.6 million |
| | 10% | 4 y 10 m | 9 y | 12 y 5 m | 65.6 million |
| House price growth (5%) | 2% | 4 y 7 m | 8 y 1 m | 11 y 4 m | 65.6 million |
| | 10% | 7 y 2 m | not within 30 years | not within 30 years | 65.6 million |
| Rate after promotion (10.75%) | 9.0% | 5 y 3 m | 10 y 2 m | 14 y 7 m | 57.3 million |
| | 11.5% | 5 y 3 m | 11 y 1 m | 14 y 7 m | 69.2 million |
| | 12.75% | 5 y 3 m | 11 y 3 m | 14 y 7 m | 75.4 million |
| Minimum down payment (30%) | 20% | 3 y 5 m | 10 y 11 m | 14 y 7 m | 74.9 million |
| | 40% | 6 y 10 m | 10 y 11 m | 14 y 7 m | 56.2 million |
| Monthly spending (10 million) | 5 million | 4 y 3 m | 9 y 5 m | 12 y 10 m | 65.6 million |
| | 15 million | 6 y 7 m | 12 y 6 m | 16 y 6 m | 65.6 million |

The minimum down payment ratio moves the down payment date but not the loan date here: by the time income passes the test, savings are well above 40% of the price, and they all go into the down payment.

### 4.6. Comparison across districts (RQ5)

The same apartment (70 m², 2 bedrooms, 2 bathrooms) priced by M5-v2 in each district's ward label with the most listings, base scenario, same finances as Section 4.5. Six districts are left out because the model flags low location support (Hoàn Kiếm, Thạch Thất, Mê Linh, Thanh Oai, Chương Mỹ, Sóc Sơn).

| District (ward label) | Training listings | Model price (bn) | Minimum down payment | Loan test | Cash | Income needed today (minimum down payment) |
| --- | ---: | ---: | --- | --- | --- | ---: |
| Đan Phượng (Ô Diên mới) | 57 | 3.07 | 3 y 9 m | 7 y 3 m | 11 y 5 m | 47.8 million |
| Hoài Đức (An Khánh mới) | 277 | 3.72 | 4 y 7 m | 9 y 4 m | 13 y 3 m | 57.8 million |
| Gia Lâm (Gia Lâm mới) | 429 | 3.90 | 4 y 10 m | 10 y 1 m | 13 y 9 m | 60.7 million |
| Long Biên (Phúc Lợi mới) | 476 | 4.21 | 5 y 3 m | 10 y 11 m | 14 y 6 m | 65.4 million |
| Hà Đông (Hà Đông mới) | 913 | 4.22 | 5 y 3 m | 10 y 11 m | 14 y 7 m | 65.6 million |
| Hoàng Mai (Hoàng Liệt mới) | 1,093 | 4.34 | 5 y 4 m | 11 y 1 m | 14 y 10 m | 67.4 million |
| Đông Anh (Đông Anh mới) | 92 | 4.35 | 5 y 4 m | 11 y 1 m | 14 y 10 m | 67.5 million |
| Thanh Trì (Thanh Trì mới) | 256 | 4.71 | 5 y 10 m | 12 y 1 m | 15 y 9 m | 73.1 million |
| Bắc Từ Liêm (Phú Diễn mới) | 583 | 4.83 | 6 y | 12 y 6 m | 16 y 1 m | 75.1 million |
| Hai Bà Trưng (Vĩnh Tuy mới) | 273 | 5.10 | 6 y 3 m | 13 y 1 m | 16 y 9 m | 79.3 million |
| Nam Từ Liêm (Từ Liêm mới) | 1,479 | 5.17 | 6 y 4 m | 13 y 4 m | 16 y 11 m | 80.3 million |
| Tây Hồ (Phú Thượng mới) | 613 | 5.73 | 7 y | 14 y 10 m | 18 y 2 m | 89.1 million |
| Thanh Xuân (Thanh Xuân mới) | 869 | 6.16 | 7 y 6 m | 15 y 10 m | 19 y 1 m | 95.7 million |
| Cầu Giấy (Cầu Giấy mới) | 952 | 6.21 | 7 y 6 m | 16 y | 19 y 3 m | 96.4 million |
| Đống Đa (Giảng Võ mới) | 255 | 7.09 | 8 y 6 m | 17 y 11 m | 21 y 1 m | 110.2 million |
| Ba Đình (Giảng Võ mới) | 174 | 7.17 | 8 y 6 m | 18 y 1 m | 21 y 2 m | 111.4 million |

Training listings are the rows per district in M5's development (training) set. Model prices carry an average error of about 1.25 billion VND, so neighbouring districts are not reliably different.

### 4.7. Takeaways

- **RQ4.** Saving the minimum down payment is not the same as passing the repayment test. With 25 million income, the base case reaches the 30% down payment after 5 years 3 months, the loan passes the simulated test after 10 years 11 months (when savings cover about 70% of the then-higher price), and cash after 14 years 7 months.
- Putting all savings into the down payment matters: with a down payment fixed at the minimum, the base loan never passed before cash, and the optimistic loan passed 3 years 5 months later (8 y 1 m instead of 4 y 8 m).
- **RQ5.** House price growth matters most: the cash date is 11 years 4 months at 2% versus more than 30 years at 10%, where no loan passes either. District comes next: loan test 7 years 3 months (Đan Phượng) to 18 years 1 month (Ba Đình). Salary growth (3% vs 10%) moves the loan date by 7 years 3 months, spending ±5 million by about 1.5 years, and the rate after the promotion (9% to 12.75%) by about 1 year.
- The minimum down payment ratio changes when the down payment is first reached and the income needed to borrow at once, but not the loan date in the base case.
- In the conservative case house prices (10%/year) outgrow salaries (3%/year), so waiting makes the loan test harder.
- All results depend on the assumptions in Section 3 and on listing prices. Passing the simulated test is not a bank approval.

## 5. Dashboard

`app.py` (Streamlit) has a HUST header and three tabs: **Affordability** (the model, the scenarios and the simulator), **Housing market** (M4's EDA figures and key counts, shown as delivered) and **Price model** (M5-v2 facts, RF v1 vs LightGBM v2, error by price band, input schema and CV configurations, read from `models/v2/model_metadata.json` and `results/`; nothing is recomputed).

- **Inputs (sidebar).** The apartment (district, ward, area, rooms for the model, or a typed price); take-home income, expenses, yearly expense growth and savings; the base scenario's salary growth, house price growth, minimum down payment ratio, loan term, promotional and later loan rates, DTI limit, savings rate and fee rate (defaults from the config, with a reset button); the down payment rule (all available savings, the default, or exactly the minimum), a reserve kept after the purchase, repayment method, a rate stress test, a minimum monthly buffer and the horizon. The financial inputs sit in one form and apply when "Check affordability" is pressed, so several values can be changed before the page recomputes.
- **Results.** The selected scenario shows the price, three milestones, initial savings and monthly balance. The comparison table covers all three scenarios and supports CSV download. For each scenario: the loan at the purchase month (price, minimum and actual down payment, fee, loan, first and highest payment, DTI, money left each month) or, without a loan, the condition that fails; savings against the money needed; income against the DTI ceiling, the buffer ceiling (income − expenses − buffer) and the highest payment of the loan needed to buy at that month (price minus available savings); and principal/interest per loan year. A warning appears when income does not exceed expenses or savings turn negative. The loan milestone is labelled "passes the simulated repayment test", and a disclaimer states that this is not a bank approval or financial advice.
- **Comparison (RQ5).** A table of the three scenarios and, with a model price, the same apartment in every district with enough data (the table of Section 4.6, recomputed for the user's inputs when the button "Calculate district comparison" is pressed; results for older inputs are hidden). In the district chart a filled dot is a milestone reached; an empty ring at the horizon is not reached; the loan milestone has no dot when cash comes first.
- **Transparency.** Model error, warnings, the repayment schedule and every assumption with its source sit in folded sections; values the user typed are marked as such. If the model cannot load or predict, the app shows the error and switches to a typed price.

### Earlier interface

Figures M6-1 through M6-5 document the previous layout. Run the current app for the English interface and scenario selector.

![Dashboard overview](../results/m6/m6_app_overview.png)

*Figure M6-1. Reference apartment from Section 4.2: model prices and the three milestones per scenario.*

![Dashboard with typed price](../results/m6/m6_app_manual_price.png)

*Figure M6-2. Typed price from Section 4.4, with the base-scenario charts.*

![District comparison](../results/m6/m6_app_districts.png)

*Figure M6-3. District comparison for the reference apartment (Section 4.6).*

![Data tab](../results/m6/m6_app_data_tab.png)

*Figure M6-4. Data tab: M4's EDA figures and counts, unchanged.*

![Model tab](../results/m6/m6_app_model_tab.png)

*Figure M6-5. Model tab: M5-v2 metadata and evaluation files, unchanged.*

## 6. Verification

| Team plan PASS criterion | Evidence |
| --- | --- |
| Results match formulas and tests | 121 M6 tests: `test_simulation` 33, `test_mortgage` 33, `test_scenarios` 18, `test_dashboard` 37. They cover hand-worked examples, r = 0, month 0, expenses ≥ income, down payment reached but loan never affordable, rate reset after the promotion, invalid input and not reached, plus the team leader's regression cases: 90% of the price saved gives a 10% loan (3 bn price, 2.7 bn saved: loan 300 million instead of 2.1 billion), savings covering the whole price give a cash purchase with no loan schedule, and the app renders when only month 0 exists; expenses growing after each 12 months (10 → 10.3 million at month 13), the fee following the price (4 → 8 billion: 20 → 40 million), the buffer checked with that month's expenses, a deficit kept negative, and the loan KPIs and failing-condition text. Nine reserve regression tests cover the cash target, interest on the full balance, purchase-month fees, input validation, both down payment modes, cash versus loan and the chart. |
| App runs from a clean environment | Isolated Python 3.12 environment with `deploy/requirements.txt`: 126 tests pass (the 120 above plus M5's 6 `test_ml_v2`), including six app smoke tests (model and typed price with both down payment rules; typed base-scenario values and the district comparison; savings covering the price with and without a reserve; deficit warning, new inputs and loan KPIs; data and model tabs; model failure). A Windows clone first failed the model hash check because of line endings; fixed with `.gitattributes`. |
| Scenarios and limits shown | Assumptions table with sources in the app (typed values marked); model error and warnings shown next to prices. |
| Offline demo or fallback screenshots | `results/m6/*.png`; typed-price mode works without the model. |

**Reserve regression example.** With a price of 3 billion VND, a fixed fee of 15 million,
savings of 3.015 billion and a reserve of 500 million, the cash target is 3.515 billion.
At 25 million income and 10 million expenses per month, with all interest and growth
rates set to 0, the first cash month is 34; 510 million remains after the purchase.
Savings of exactly 3.515 billion allow a cash purchase at month 0 with 500 million left.

## 7. Limitations

- Scenarios, not forecasts. Growth rates and rates after the promotion are assumptions.
- Prices are advertised listing prices, not transaction prices. The model's high/low prices are not prediction intervals, and its MAE (about 1.25 billion VND) is large relative to apartment prices.
- By default all savings after the fee go into the down payment and the reserve is 0, so the buyer keeps no cash after the purchase; a reserve can be set in the app and is kept for both cash purchases and purchases with a loan.
- Income and expenses are the user's figures. Expense growth is a single typed rate for all scenarios (default 0, i.e. no inflation); income and expenses change once a year; job loss is not modelled. A deficit is shown but no consumer-loan interest is charged on it.
- The repayment test (DTI, buffer, rate schedule) is not a credit decision: documents, age, bank valuation (assumed equal to the purchase price) and loan limits are not checked. Early repayment fees, insurance, taxes and purchase costs beyond the 0.5% fee (on the price of the purchase month) are not included. Cash flow after the purchase is not simulated.
- The market tab and EDA report use the same 11,051 accepted housing listings. The planner displays one scenario at a time and exports a three-scenario comparison as CSV.
- M2's `financial_assumptions.csv` was not delivered. The config uses the same columns, so it can be swapped in.
- On Windows, set `PYTHONUTF8=1` before running (M5's `predict.py` reads files without an explicit encoding).

## 8. Reproduction and references

Install and run instructions are in the root `README.md` (section "Simulation & App — Member 6"); module details are in `src/simulation/README.md`.

```text
config/simulation_scenarios.csv  a7b5728eb14166a4f79e950dde54ae80ae0ca77294a58ea002a303b68dd2e16e
models/v2/lightgbm_model.txt      5497396bf530d40451e8afd279793373798b80f7393fb961c74ab3a1ea218c4f
```

- Project Action Plan, Member 6 (A1–A3) and PASS criteria.
- M2, `reports/mortgage_products.docx` (loan products, accessed 1 Dec 2026).
- M4, `reports/eda_findings.md` (median price, salary midpoints); M5, `README_ML_FINAL.md` (integration contract).
- Decree 10/2022/NĐ-CP on registration fees, Article 8.
- Scenario sources (VnEconomy, VIR, Báo Đầu tư, Vietbao, VPBank, Tiền Phong) with URLs and dates in `config/simulation_scenarios.csv`.
