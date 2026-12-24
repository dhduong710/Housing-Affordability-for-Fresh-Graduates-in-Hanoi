# ML & Evaluation — Member 5

Release: `dq-release-2026-12-03-v1`; seed 4142; development 8840 / test 2211. Target: advertised price in VND, not transaction price.

Winner selected by pooled development OOF MAE: **forest (log, {'max_depth': None, 'max_features': 0.7, 'min_samples_leaf': 3, 'n_estimators': 100})**.

| Model | Target | CV MAE (million VND) | Test MAE (million VND) | Test RMSE (million VND) | Test R² | Selected by CV |
|---|---|---:|---:|---:|---:|---|
| forest | log | 1437.01 | 1403.22 | 3720.64 | 0.7507 | Yes |
| tree | log | 1687.89 | 1637.15 | 4120.44 | 0.6942 | No |
| district_unit_median | raw | 1781.36 | 1811.86 | 4464.47 | 0.6410 | No |
| ridge | raw | 1894.71 | 1945.10 | 3868.64 | 0.7304 | No |
| linear | raw | 1904.62 | 1950.14 | 3768.48 | 0.7442 | No |
| global_median | raw | 3632.99 | 3687.87 | 7612.05 | -0.0437 | No |

## Error analysis

| Actual price band | n | MAE (million VND) | Bias (million VND) |
|---|---:|---:|---:|
| <3bn | 151 | 515.38 | 447.16 |
| 3–<5bn | 597 | 605.50 | 346.01 |
| 5–<10bn | 1046 | 935.13 | 34.71 |
| >=10bn | 417 | 4040.95 | -2512.88 |

Unseen location pairs in test: 0. Low support groups (<30 rows) are flagged in subgroup_metrics.csv. See largest_errors.csv, feature_ablation.csv (development only), and permutation_importance.csv (post-selection diagnostics; not causal).

## Limitations
- Group IDs are suspected-duplicate controls, not verified apartment identities. No cross-source, out-of-time or unseen-project validation.
- One portal/snapshot; source QA is provisional. Full-snapshot descriptive EDA existed before split; test is held out from this ML selection, not external.
- MAE describes average error, not an individual prediction interval. No price forecast or mortgage approval.
- Nonpositive predictions are clipped to 1 VND, identically for CV/test/inference. No target-derived inputs.
- All learned models fit imputation, scaling and encoding inside training folds. Ablation uses fixed best learned-family settings and is diagnostic only.

## Reproduction
See README_ML.md and results/ml/*.csv. Libraries: NumPy, pandas, scikit-learn, SciPy, Matplotlib, joblib, threadpoolctl.
