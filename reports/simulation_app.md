# Financial Simulation & Dashboard

**Housing Affordability for Fresh Graduates in Hanoi**  
IT4142E · Member 6 — Financial Simulation & Dashboard  
Price model: M5-v2 LightGBM, dataset `dq-release-2026-12-03-v1` · Scenarios: `config/simulation_scenarios.csv` · Code: branch `feature/cash-purchase-simulator`

## 1. Question and scope

This module answers two research questions of the Project Description (§1.2, translated):

- **RQ4.** Given take-home pay, expenses, current savings and stated growth assumptions, how long does it take to save enough for a cash purchase or for the down payment? (Sections 4.1–4.4)
- **RQ5.** How do the results change when the district, salary growth, house price growth, interest rate, down payment ratio and spending are adjusted? (Sections 4.5–4.6)

In practice: given an apartment price, a take-home income, monthly expenses and current savings, how long until a person can (1) pay the down payment, (2) take a loan they can repay, and (3) buy with cash, under three scenarios? Results are calculations under stated assumptions, not forecasts and not loan approvals.

| Input | Source |
| --- | --- |
| Apartment price | M5-v2 `predict_price` (district, ward, area, rooms), or typed by the user |
| Take-home income, expenses, savings | The user. Advertised TopCV salaries are not take-home pay and are not filled in automatically. |
| Growth, interest, down payment, term, DTI, fee | `config/simulation_scenarios.csv` (3 scenarios, each value marked observed or assumed, with source and date). The base scenario's values can also be typed in the app. |

## 2. Method

One step is one month; month 0 is today. Money is integer VND, rounded to 1 VND with `Decimal` and ROUND_HALF_UP.

| Quantity | Rule | Note |
| --- | --- | --- |
| Savings | S(t) = S(t−1) × (1 + r_s/12) + I(t) − E | Interest only on a positive balance |
| Income | I(t) = I(1) × (1 + g_I)^⌊(t−1)/12⌋ | Raise once a year (months 13, 25, …); expenses stay constant |
| House price | P(t) = P(0) × (1 + g_h)^(t/12) | Grows every month |
| Fee | F = 0.5% × P(0) | Registration fee only |
| Loan payment | A = L × r / [1 − (1 + r)^(−n)], r = annual rate / 12; A = L / n if r = 0 | Recomputed on the remaining balance and term when the promotional rate ends |

Each milestone is the first month that satisfies:

1. **Down payment:** S(t) ≥ d × P(t) + F.
2. **Affordable loan:** the down payment is reached, the **highest** payment over the whole loan (after the promotion ends) ≤ DTI × I(t), and I(t) − E − highest payment ≥ a buffer (default 0). Only income at the purchase month counts, not future raises.
3. **Cash:** S(t) ≥ P(t) + F.

A milestone not met within the horizon (30 years in the app) is reported as not reached. If cash comes before an affordable loan, the loan milestone is `cash_first`. A declining-balance method (equal principal, interest on the remaining balance) is also available. With all optional rates set to 0, the savings rule reduces to the team plan's S(t+1) = S(t) + I − E.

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
| Registration fee | 0.5% | 0.5% | 0.5% | Observed: Decree 10/2022/NĐ-CP, Art. 8 |

Full sources, dates and URLs are in the CSV. No State Bank DTI cap for personal home loans was found, so DTI is a bank-guidance assumption. It is unclear whether HSBC's 10.75% reference rate already includes its 0.75-point margin.

## 4. Results

### 4.1. When a loan becomes affordable

Under each scenario's loan terms, the highest monthly payment is a fixed share of the house price. The DTI test therefore becomes a price-to-income limit: **P(t) ≤ k × I(t)**.

| | Conservative | Base | Optimistic |
| --- | ---: | ---: | ---: |
| Loan share of price | 60% | 70% | 80% |
| Highest payment per 1 billion VND borrowed | 10.13 million | 9.54 million | 8.35 million |
| Highest vs first payment | +21% | +41% | +24% |
| Price limit k (price ≤ k × monthly income) | ≈ 59 | ≈ 64 | ≈ 75 |

In the base scenario, a 4.22-billion-VND apartment needs a take-home income of about **65.6 million VND/month** at the purchase month, and a 6.40-billion apartment (M4's median advertised price) about 99.4 million. For comparison, M4 reports a median advertised entry-level salary midpoint of 13.5 million VND/month, whose gross/net basis is unknown. The limit ignores the buffer and assumes the down payment is already saved.

### 4.2. Reference apartment

Hà Đông, ward "Hà Đông mới", 70 m², 2 bedrooms, 2 bathrooms (the reference input in `README_ML_FINAL.md` and the app default). Illustrative finances: take-home income 25 million, expenses 10 million, savings 200 million VND.

| Milestone | Conservative (5.32 bn) | Base (4.22 bn) | Optimistic (3.41 bn) |
| --- | --- | --- | --- |
| Down payment | not within 30 years | 5 years 2 months | 2 years 4 months |
| Affordable loan | not within 30 years | never before cash | 8 years 1 month |
| Cash | not within 30 years | 14 years 6 months | 8 years 9 months |

In the optimistic case the loan passes at month 97: the price is then 4.00 billion, the loan 3.20 billion, and the highest payment 26.7 million, or 49.9% of the 53.6-million income.

### 4.3. Sensitivity to income

Same apartment, expenses 10 million, savings 200 million. 13.5 and 17.5 million are M4's median and Q3 advertised salary midpoints, used here only as illustrative take-home values.

| Income (million/month) | Base: down payment | Base: cash | Optimistic: affordable loan | Optimistic: cash |
| ---: | --- | --- | --- | --- |
| 13.5 | 11 y 7 m | 25 y 5 m | never before cash | 13 y 11 m |
| 17.5 | 8 y 3 m | 20 y 3 m | never before cash | 11 y 7 m |
| 25 | 5 y 2 m | 14 y 6 m | 8 y 1 m | 8 y 9 m |
| 35 | 3 y 5 m | 10 y 6 m | 4 y 1 m | 6 y 8 m |
| 50 | 2 y 3 m | 7 y 4 m | 1 y 1 m | 4 y 11 m |

In the base scenario the loan never passes before cash at any of these incomes. In the conservative scenario no loan and no cash purchase is reached within 30 years; the down payment is reached only at 35 million (12 y 9 m) and 50 million (5 y 7 m).

### 4.4. Typed price

A typed price of 3 billion VND, income 50 million, expenses 15 million, savings 200 million:

| Milestone | Conservative | Base | Optimistic |
| --- | --- | --- | --- |
| Down payment | 2 years 11 months | 1 year 9 months | 1 year |
| Affordable loan | never before cash | 1 year 9 months | 1 year |
| Cash | 13 years 5 months | 5 years 11 months | 4 years 10 months |

Base loan at month 21: price 3.27 billion, loan 2.29 billion, first payment 15.4 million, highest payment 21.8 million (40.8% of a 53.5-million income).

### 4.5. One factor at a time (RQ5)

Starting point: the reference apartment (4.22 billion), the base scenario, income 25 million, expenses 10 million, savings 200 million. Each row changes one factor and keeps the rest. The last column is the income that passes the DTI test at today's price: highest payment ÷ 43%.

| Factor (base value) | New value | Down payment | Cash | Income needed for the loan today |
| --- | --- | --- | --- | ---: |
| Base case | — | 5 y 2 m | 14 y 6 m | 65.6 million |
| Salary growth (7%) | 3% | 5 y 10 m | 19 y 11 m | 65.6 million |
| | 10% | 4 y 10 m | 12 y 5 m | 65.6 million |
| House price growth (5%) | 2% | 4 y 7 m | 11 y 4 m | 65.6 million |
| | 10% | 7 y 1 m | not within 30 years | 65.6 million |
| Rate after promotion (10.75%) | 9.0% | 5 y 2 m | 14 y 6 m | 57.3 million |
| | 11.5% | 5 y 2 m | 14 y 6 m | 69.2 million |
| | 12.75% | 5 y 2 m | 14 y 6 m | 75.4 million |
| Down payment (30%) | 20% | 3 y 5 m | 14 y 6 m | 74.9 million |
| | 40% | 6 y 10 m | 14 y 6 m | 56.2 million |
| Monthly spending (10 million) | 5 million | 4 y 3 m | 12 y 10 m | 65.6 million |
| | 15 million | 6 y 7 m | 16 y 6 m | 65.6 million |

In none of these rows does the loan pass the DTI test before the cash purchase (with 10% house price growth, not within 30 years).

### 4.6. Comparison across districts (RQ5)

The same apartment (70 m², 2 bedrooms, 2 bathrooms) priced by M5-v2 in each district's ward label with the most listings, base scenario, same finances as Section 4.5. Six districts are left out because the model flags low location support (Hoàn Kiếm, Thạch Thất, Mê Linh, Thanh Oai, Chương Mỹ, Sóc Sơn).

| District (ward label) | Training listings | Model price (bn) | Down payment | Cash | Income needed for the loan today |
| --- | ---: | ---: | --- | --- | ---: |
| Đan Phượng (Ô Diên mới) | 57 | 3.07 | 3 y 9 m | 11 y 4 m | 47.8 million |
| Hoài Đức (An Khánh mới) | 277 | 3.72 | 4 y 7 m | 13 y 2 m | 57.8 million |
| Gia Lâm (Gia Lâm mới) | 429 | 3.90 | 4 y 10 m | 13 y 8 m | 60.7 million |
| Long Biên (Phúc Lợi mới) | 476 | 4.21 | 5 y 2 m | 14 y 6 m | 65.4 million |
| Hà Đông (Hà Đông mới) | 913 | 4.22 | 5 y 2 m | 14 y 6 m | 65.6 million |
| Hoàng Mai (Hoàng Liệt mới) | 1,093 | 4.34 | 5 y 4 m | 14 y 10 m | 67.4 million |
| Đông Anh (Đông Anh mới) | 92 | 4.35 | 5 y 4 m | 14 y 10 m | 67.5 million |
| Thanh Trì (Thanh Trì mới) | 256 | 4.71 | 5 y 9 m | 15 y 9 m | 73.1 million |
| Bắc Từ Liêm (Phú Diễn mới) | 583 | 4.83 | 5 y 11 m | 16 y 1 m | 75.1 million |
| Hai Bà Trưng (Vĩnh Tuy mới) | 273 | 5.10 | 6 y 3 m | 16 y 8 m | 79.3 million |
| Nam Từ Liêm (Từ Liêm mới) | 1,479 | 5.17 | 6 y 4 m | 16 y 10 m | 80.3 million |
| Tây Hồ (Phú Thượng mới) | 613 | 5.73 | 7 y | 18 y 2 m | 89.1 million |
| Thanh Xuân (Thanh Xuân mới) | 869 | 6.16 | 7 y 5 m | 19 y 1 m | 95.7 million |
| Cầu Giấy (Cầu Giấy mới) | 952 | 6.21 | 7 y 6 m | 19 y 2 m | 96.4 million |
| Đống Đa (Giảng Võ mới) | 255 | 7.09 | 8 y 5 m | 21 y | 110.2 million |
| Ba Đình (Giảng Võ mới) | 174 | 7.17 | 8 y 6 m | 21 y 2 m | 111.4 million |

Training listings are the rows per district in M5's development (training) set. In every district the loan does not pass before the cash purchase. Model prices carry an average error of about 1.25 billion VND, so neighbouring districts are not reliably different.

### 4.7. Takeaways

- **RQ4.** Saving the down payment is not the same as being able to repay. With 25 million income, the base case reaches the down payment after 5 years 2 months, but the loan never passes the DTI test before cash (14 years 6 months).
- **RQ5.** House price growth matters most for the cash date: 11 years 4 months at 2% versus more than 30 years at 10%. District comes next: 11 years 4 months (Đan Phượng) to 21 years 2 months (Ba Đình). Salary growth (3% vs 10%) moves it by 7 years 6 months, spending ±5 million by 1 year 8 months to 2 years.
- The rate after the promotion and the down payment ratio change the loan test, not the cash date. A 20% down payment is saved 1 year 9 months sooner than 30%, but then needs 74.9 instead of 65.6 million income to borrow.
- In the conservative case house prices (10%/year) outgrow salaries (3%/year), so waiting makes the loan test harder.
- All results depend on the assumptions in Section 3 and on listing prices.

## 5. Dashboard

`app.py` (Streamlit) puts the model, the scenarios and the simulator on one page.

- **Inputs (sidebar).** The apartment (district, ward, area, rooms for the model, or a typed price); take-home income, expenses and savings; the base scenario's salary growth, house price growth, down payment ratio, loan term, promotional and later loan rates and DTI limit (defaults from the config, with a reset button); repayment method, a rate stress test, a minimum monthly buffer and the horizon.
- **Results.** The base-case answer as one large number, the three scenario prices, and the three milestones per scenario. For each scenario: savings against the money needed, income against the DTI ceiling and the highest payment for the house at that month's price, and principal/interest per loan year.
- **Comparison (RQ5).** A table of the three scenarios and, with a model price, the same apartment in every district with enough data (the table of Section 4.6, recomputed for the user's inputs).
- **Transparency.** Model error, warnings, the repayment schedule and every assumption with its source sit in folded sections; values the user typed are marked as such. If the model cannot load or predict, the app shows the error and switches to a typed price.

![Dashboard overview](../results/m6/m6_app_overview.png)

*Figure M6-1. Reference apartment from Section 4.2: model prices and the three milestones per scenario.*

![Dashboard with typed price](../results/m6/m6_app_manual_price.png)

*Figure M6-2. Typed price from Section 4.4, with the base-scenario charts.*

![District comparison](../results/m6/m6_app_districts.png)

*Figure M6-3. District comparison for the reference apartment (Section 4.6).*

## 6. Verification

| Team plan PASS criterion | Evidence |
| --- | --- |
| Results match formulas and tests | 85 M6 unit tests: `test_simulation` 21, `test_mortgage` 20, `test_scenarios` 17, `test_dashboard` 27. They cover hand-worked examples, r = 0, month 0, expenses ≥ income, down payment reached but loan never affordable, rate reset after the promotion, invalid input and not reached. |
| App runs from a clean environment | Fresh clone and new Python 3.12 environment: 91 tests pass (the 85 above plus M5's 6 `test_ml_v2`), including three app smoke tests (model and typed price; typed base-scenario values and the district comparison; model failure). A Windows clone first failed the model hash check because of line endings; fixed with `.gitattributes`. |
| Scenarios and limits shown | Assumptions table with sources in the app (typed values marked); model error and warnings shown next to prices. |
| Offline demo or fallback screenshots | `results/m6/*.png`; typed-price mode works without the model. |

## 7. Limitations

- Scenarios, not forecasts. Growth rates and rates after the promotion are assumptions.
- Prices are advertised listing prices, not transaction prices. The model's high/low prices are not prediction intervals, and its MAE (about 1.25 billion VND) is large relative to apartment prices.
- Income and expenses are the user's figures. Expenses stay constant (no inflation), income rises once a year, and job loss is not modelled.
- The bank valuation is assumed equal to the purchase price. Loan limits, early repayment fees, insurance, taxes and purchase costs beyond the 0.5% fee are not included.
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
