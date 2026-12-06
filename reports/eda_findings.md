# Exploratory Data Analysis & Findings

**Housing Affordability for Fresh Graduates in Hanoi**  
IT4142E · Member 4 — EDA & Visualization  
Dataset schema: `dq-integration-v2` · Snapshot: November 2026

## 1. Scope and methodology

This report addresses RQ1 (advertised apartment prices) and RQ2 (advertised entry-level salaries). It summarizes observed posting rows rather than unique apartments, vacancies, completed transactions or actual earnings. Housing and job records are independent samples and are not joined row by row.

| Analysis sample | Records | Source / collection window (UTC) |
| --- | ---: | --- |
| Raw housing listings | 15,723 | Batdongsan.com.vn |
| Accepted housing listings | 11,424 (72.7% of raw) | Batdongsan.com.vn, 4 Nov 2026 |
| Raw job postings | 17,131 | TopCV |
| Salary clean (all experience levels) | 5,873 | TopCV, 3–11 Nov 2026 |
| Raw Hanoi + 0–12 months experience intersection | 4,348 | TopCV |
| In-scope postings with numeric salary labels | 3,493 | TopCV |
| In-scope postings with comparable monthly midpoints | 3,210 | TopCV |
| Positive closed salary intervals (primary distribution sample) | 3,204 | TopCV |

Housing uses all accepted rows from Member 3. Geographic labels retain the source administrative reference (`source_labels_no_boundary_remapping`). Salary scope requires explicitly Hanoi and an experience interval intersecting [0, 12] months, using Member 3's boundary-aware parsers. A numeric salary label is not necessarily a comparable salary. Disclosure is calculated on the raw in-scope denominator because the cleaned file already excludes unlabelled salaries. Monthly midpoint analysis requires two strictly positive VND/month bounds; 283 labelled rows lack comparable midpoints and six more have a nonpositive bound. No FX rate, work hours, missing bounds or gross-to-net conversion is invented. Multi-location and review-flagged rows remain in the primary sample; a narrower subset is used for sensitivity analysis.

Statistics are descriptive: counts, median, quartiles (Q1/Q3), mean, sample skewness and pairwise-complete Spearman correlation. Tukey's 1.5 × IQR rule flags potential outliers, without deleting them. A descriptive threshold of 30 observations is used for district and room-count charts and to mark sparse occupational groups. Housing price bands are analyst-defined: under 3, 3–under 5, 5–under 10 and 10+ billion VND. Neither threshold nor price bands are official classifications or guarantees of statistical precision.

## 2. Main findings

### 2.1. Housing prices have a long upper tail

The median advertised price is **6.40 billion VND** (Q1–Q3: 4.50–9.00 billion), versus a mean of 8.07 billion. Median unit price is **75.62 million VND/m²** (Q1–Q3: 63.15–93.67 million). Total-price skewness is 5.46 and 828 of 11,424 listings (7.25%) are flagged by the 1.5 × IQR rule. Log-price skewness is 0.71, supporting an experimental log-target comparison. High prices can describe genuine premium listings; the upper tail is not proof of error. Retain it for descriptive analysis and check model performance on the original VND scale.

![H01. Advertised price and unit-price distributions](../results/figures/housing_price_distribution.png)

*Figure H01. Full-range price histograms, including a logarithmic price axis. Source: Batdongsan.com.vn, accepted housing snapshot, n = 11,424.*

### 2.2. Location matters, but district coverage is uneven

Among district labels with at least 30 listings, median unit prices range from **43.62 million VND/m² in Đan Phượng** (n = 82; rounded from 43.615) to **144.66 million in Ba Đình** (n = 214). The three largest samples — Nam Từ Liêm (1,902), Hoàng Mai (1,445) and Hà Đông (1,212) — account for 4,559 listings (39.91%). Four district labels have fewer than 30 listings (13 rows combined), while Hoàn Kiếm has only 30 and unusually wide price dispersion (IQR/median = 8.97). These are observed differences, not controlled location premiums. Listing mix and unequal coverage can affect the comparisons.

![H02. District medians and IQRs](../results/figures/housing_district_prices.png)

*Figure H02. District price and unit-price medians with Q1–Q3 intervals; 18 district labels, n = 11,411. Source: Batdongsan.com.vn. Intervals are descriptive, not confidence intervals.*

### 2.3. Larger apartments and higher room counts tend to cost more

Spearman correlation between area and total price is **0.832** (n = 11,424). Median price is 3.20 billion VND for one bedroom (n = 644), 5.00 billion for two (n = 5,014) and 8.20 billion for three (n = 4,269). For one, two and three bathrooms, corresponding medians are 3.50, 6.60 and 13.80 billion VND (n = 1,416; 8,001; 623). Area and bedroom count also correlate strongly (ρ = 0.826, n = 10,607). Room counts may add information but share information with area; the associations do not establish independent causal effects. Validate incremental predictive utility on training/validation data.

![H03. Area, bedrooms and bathrooms](../results/figures/housing_area_rooms.png)

*Figure H03. Area-price scatter and room-count box plots. Price axes are logarithmic; room groups with n < 30 or missing counts are omitted only from room plots. Source: Batdongsan.com.vn.*

### 2.4. Lower-price listings are a small part of the sample

Only **701 listings (6.14%)** are below 3 billion VND. The 3–under 5 billion band contains 2,932 listings (25.67%); the 5–under 10 billion band contains 5,533 (48.43%); and 10+ billion contains 2,258 (19.77%). The sample is concentrated above 5 billion and should not be treated as an inventory of all low-cost homes. Member 5 should report errors separately for lower-price listings, since their representation is limited and they are relevant to the affordability question.

![H04. Price segment composition](../results/figures/housing_price_segments.png)

*Figure H04. Share of accepted listings by fixed price band. Source: Batdongsan.com.vn, n = 11,424.*

### 2.5. Core housing attributes are substantially more complete than optional fields

Area and normalized district/ward have no missing values. Bedrooms and bathrooms are missing in **7.15% (817 rows)** and **10.36% (1,184 rows)** respectively. Project name is missing in 99.84%, furniture in 99.87%, and floor in 100%. This supports an area/location/room-count baseline rather than relying on detail-only fields. Missingness reflects collection coverage, not the absence of these apartment attributes. Sparse projects and missing room counts should be considered when examining model errors.

![H05. Completeness and feature correlations](../results/figures/housing_feature_analysis.png)

*Figure H05. Missingness for candidate features and pairwise Spearman correlations of numeric fields. Source: Batdongsan.com.vn; pair counts are shown in the housing notebook.*

### 2.6. Salary disclosure is incomplete even within the entry-level scope

Of 4,348 raw postings explicitly in Hanoi with experience requirements intersecting 0–12 months, **3,493 (80.34%)** have a numeric monetary salary label; 855 do not. Only 3,204 (73.69% of the in-scope raw rows) qualify for the positive closed-interval analysis. Computing disclosure from the clean file would incorrectly report 100% because of its selection policy. Only TopCV is supplied, so differences between websites cannot be estimated. The rate is a sample disclosure rate, not a population statistic.

![S01. Salary sample and disclosure](../results/figures/salary_sample_coverage.png)

*Figure S01. Sequential scope and salary availability counts. Source: TopCV raw snapshot and Member 3 clean output; denominator = 4,348 posting rows.*

### 2.7. Salary midpoints are right-skewed and sensitive to eligibility details

The median advertised midpoint is **13.50 million VND/month** (Q1–Q3: 10.50–17.50 million), versus a mean of 15.32 million; skewness is 12.69. There are 154 IQR-flagged midpoints among 3,204 observations (4.81%), with a maximum of 350 million VND/month. Restricting to single-location postings without upstream review flags changes the median to 12.50 million (n = 2,550). High or wide salary ranges can reflect compensation structures or data-quality issues; these have not been manually verified. All 3,493 in-scope labelled records have unknown salary type and gross/net basis, and 3,489 inherit an assumed monthly period. None of these statistics is a verified take-home salary.

![S02. Monthly midpoint and range width](../results/figures/salary_distribution.png)

*Figure S02. Positive closed-interval salary midpoints (log axis) and advertised range widths. Source: TopCV, n = 3,204.*

### 2.8. Occupational comparisons are useful but label coverage limits interpretation

Median midpoints are **17.50 million VND/month** for sales/customer service (n = 633) and engineering/manufacturing (n = 221), compared with **11.00 million** for HR/administration (n = 82). Software/data has only 24 usable rows; its median of 14.00 million is not a robust ranking. Among the 3,204 usable rows, 1,454 (45.38%) have unknown occupation. Groups are inferred from title keywords, while employer industry is unknown for every row. Differences may reflect role mix, compensation structure, selection and label uncertainty; no causal or population-level industry ranking is warranted.

![S03. Occupational salary medians](../results/figures/salary_occupation_groups.png)

*Figure S03. Median and Q1–Q3 of advertised midpoints by title-derived occupational group. Source: TopCV; gray marks unknown or sparse groups.*

## 3. Feature candidates for Member 5

| Candidate | Coverage | Recommendation |
| --- | ---: | --- |
| `area_m2` | 100% | Core numerical input; evaluate raw area and a log-area transformation. |
| `district_normalized` | 100% | Core categorical input; use source labels and handle unseen categories. |
| `ward_normalized` | 100% | Candidate for added geographic detail; compare with district-only baseline; consider district–ward interaction. |
| `bedrooms` | 92.85% | Candidate numerical/count feature; missingness indicator or training-fitted imputation. |
| `bathrooms` | 89.64% | Candidate numerical/count feature; same missingness treatment. |
| `area_m2 / bedrooms` | When both are known and bedrooms > 0 | Optional derived feature from inference-available fields only. |
| `project_name`, `furniture_text`, `floor_text` | 0.16%, 0.13%, 0% | Defer in this snapshot; reconsider if collection coverage improves. |

Target: `price_vnd`. Exclude `price_per_m2_million`, `price_per_m2_text`, `price_text`, `price_vnd_raw`, `detail_price_text`, derived price bands, price-bearing titles/descriptions and target-dependent QA flags from model inputs. Use IDs, URLs and `duplicate_group_id` only for provenance/split control, not prediction. If implementing an area × district-median unit-price baseline, estimate medians solely on training folds; never calculate the unit price of an inference row from its true target.

Modeling priorities: compare area/location against the addition of room features; fit imputation, encoders, transformations and any feature selection on training folds only; test log-target models on the original VND scale. Member 5 should evaluate MAE/RMSE/R² and subgroup errors (price band, district, area band, missing room fields). Sparse districts, Hoàn Kiếm's wide dispersion, the premium tail and missing room features are candidate risk groups, not empirically measured error groups. The full-snapshot EDA here is descriptive; feature selection/tuning must be confirmed without using held-out test labels.

## 4. Sample coverage and limitations

| Dimension | Observed limitation | Implication |
| --- | --- | --- |
| Housing sources/time | One portal; one collection day; 22 source district labels | No cross-portal or longitudinal inference; geographic coverage is unequal. |
| Housing selection | 2,316 review + 1,983 excluded rows (Member 3); 614 unit-price and 537 area IQR flags among accepted rows | Results are conditional on the accepted sample; potential residual errors remain. |
| Physical property identity | Listing IDs and suspected groups are not verified apartment IDs | Counts represent postings, not necessarily unique dwellings. |
| Salary scope | 579 multi-location rows; 185 review-flagged rows; 101 seniority-title conflict flags within 3,493 labelled rows | The 0–12-month intersection is an eligibility proxy, not verified graduate employment. |
| Salary identity | 42 repeated suspected-group IDs beyond first among eligible labelled rows | Counts may include repeated vacancies; no silent deduplication. |
| Salary metadata | 1,580 unknown occupation labels; all employer industries and gross/net bases unknown | Use occupational proxies cautiously; no verified industry or take-home salary estimate. |
| Source verification | Upstream manual source QA remains outstanding | Cleaning/validation success is not factual certification. |
| Representativeness | No probability sampling or complete market sampling frame | No citywide estimates, causal claims or affordability guarantees. |

## 5. Reproduction and references

Run `notebooks/housing_eda.ipynb` and `notebooks/salary_eda.ipynb` from a fresh kernel in order. Both regenerate their PNG figures at 220 dpi without changing source or processed CSVs. This report records the observed snapshot; if data change, rerun both notebooks and update the numerical claims together with the figures.

Input SHA-256 (as analyzed):

```text
data/processed/housing_clean.csv  7c7efd8cc911b1b26d8f078ccd0fdb91ab001cc235faf0c1fa9e9b40876a0269
data/processed/salary_clean.csv   4d2e82822466b1c5ca080100918649ee86fe213b863527729a50e61ced938a1d
data/raw/jobs/jobs_topcv.csv       527f65a4186d30444445c9886903260fef57248a45c4b12d5181c082523171ce
```

- Project Description & Team Assignment, sections 3.3–3.5, 7.4 and 8.3; upstream `data_dictionary.md`, `config/quality_policy.json` and `data/raw/input_manifest.json`.
- Rule et al. (2019), [Ten simple rules for writing and sharing computational analyses in Jupyter Notebooks](https://doi.org/10.1371/journal.pcbi.1007007), PLOS Computational Biology.
- Matplotlib, [The lifecycle of a plot](https://matplotlib.org/stable/tutorials/introductory/lifecycle.html).
- Scikit-learn, [Common pitfalls and recommended practices](https://scikit-learn.org/stable/common_pitfalls.html), data leakage guidance.
