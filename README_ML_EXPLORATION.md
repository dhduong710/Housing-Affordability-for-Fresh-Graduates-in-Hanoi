# M5 improvement study (development-only, 2026-12-06)

This package is an add-on, not a replacement for M5-v1. No production model, test results or existing source files are modified. The original 2,211 test rows are excluded from fitting and evaluation. The saved v1 OOF predictions are the reference; they were not re-trained. The 13 new candidates each use the same five development folds (65 fits). Exploratory CV results are subject to model-selection optimism. Independent later data is needed to confirm any new production model.

## Run from the repository root

Copy only `scripts/explore_ml.py` and `requirements-ml-exploration.txt` into the repository. Activate the existing M5 virtual environment. Run:

```bash
python -m pip install -r requirements-ml-exploration.txt
python -m pip check
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 python scripts/explore_ml.py --jobs 2
```

If LightGBM cannot load libgomp on Ubuntu: install `libgomp1` through apt. Reference environment: Python 3.13.5, scikit-learn 1.8.0, numpy 2.3.5, pandas 2.2.3, CatBoost 1.2.8, LightGBM 4.6.0. Local platform/thread differences can affect predictions; do not assume byte-identical CSV outputs. The runner verifies dataset and split hashes and checks alignment of the v1 OOF labels and fold IDs. It requires the existing M5 files at their original paths. It writes only to `results/ml_exploration/` by default. No test evaluation or model export is implemented.

`reference_results/` contains the actual reference-run OOF predictions, overall/fold metrics, post-run subgroup and budget diagnostics, empirical error ratios and verification receipt. The latter three diagnostic CSVs and receipt are computed after the run, not produced by the runner itself. Keep these separate from local outputs. In the empirical ratios file, actual/predicted quantiles are descriptive summaries by predicted price band, NOT calibrated prediction intervals or guaranteed coverage.

## Interpretation

- Best pooled OOF MAE: LightGBM log unit price (1.253617 billion VND), vs v1 1.437008 billion (12.76% lower). It improves all five fold MAEs. LightGBM log total price is effectively tied in MAE and has better RMSE/R2.
- Affordable weighted LightGBM gives the lowest under-3-billion OOF MAE (474.4 million vs 641.1 million), but increases false affordable predictions (164 vs 71). Training-only sample weights: 3 for y < 3b, 1.5 for 3b <= y < 5b, 1 otherwise. Its log unit target uses L1; compare directly with the unweighted L1 version. No target-derived value is used as an inference feature.
- No replacement of the original final model is authorized by this exploratory study. If a new independent sample is obtained, freeze the new protocol and assess the selected candidate once. Otherwise keep M5-v1 as the tested model and report new results as exploratory CV.
