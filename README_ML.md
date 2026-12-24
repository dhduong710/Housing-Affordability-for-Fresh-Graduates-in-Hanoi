# Member 5 — Machine Learning & Evaluation (IT4142E)

## Scope / frozen handoff

- Use `dq-release-2026-12-03-v1` (11,051 accepted housing listings), schema `dq-integration-v2`, grouping `housing-connected-v1`. The exact SHA-256 is in `config/ml_protocol.json`; never edit a hash to bypass a mismatch.
- Target: `price_vnd` (asking price, November 2026 snapshot). Salary and mortgage data are not model features. Do not use prices per m², listing titles, descriptions, flags, IDs or URLs as features. No future-price model.
- Upstream manual source QA remains provisional; duplicate groups are not verified physical apartment IDs. Full-snapshot EDA existed before splitting. The current EDA markdown still cites the old housing snapshot; M4 should refresh it. Do not change other members' files as part of this patch.

## Setup (WSL, repository root)

Use Python 3.12 or 3.13 and a virtual environment; this project was tested in Python 3.13.5 with the pinned ML libraries. If needed, install a compatible interpreter separately (Ubuntu 22.04 system Python 3.10 is too old). Existing EDA/collection dependencies can be installed together with ML dependencies. No GPU needed.

```bash
python --version
python -m venv .venv   # only if not already present with a compatible interpreter
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-ml.txt
python -m pip check
python -m unittest tests.test_ml_evaluation -v
python -m src.modeling.prepare
python -m src.modeling.train_model --jobs 4
python -m src.modeling.evaluate_model --jobs 4
python -m scripts.verify_ml
```

Run from the root, in order. `--jobs 2` if memory/CPU pressure. `prepare` persists the group split, `train_model` fits 24 candidates × 5 folds on development only and runs 3 additional ablations × 5 folds; `evaluate_model` checks the frozen selection and evaluates exactly 6 family representatives. Do not delete or modify the frozen selections to tune after seeing test scores. Exact reproducibility checks use code, config, data and environment hashes; library versions are pinned. For a truly new dataset or protocol, version the experiment and preserve old outputs; a new untouched test set is needed for claims after test-driven changes.

## Methodology

- GroupShuffleSplit 80/20, seed 4142; GroupKFold 5 folds on development. IDs sorted before split; same folds for all candidates. All preprocessing fit inside each fold.
- Inputs: area, district, ward, bedrooms, bathrooms. Geographic encoding uses district alone in district-only ablation, or district–ward composite in full/area-location; no price-derived features. Numerical median imputation + missingness indicators, scaling and one-hot encoding. `handle_unknown=ignore` in evaluation, unknown location pairs blocked in inference.
- Global median and area × training district median unit price (global unit-price fallback) are baselines. Linear, Ridge, Decision Tree, Random Forest compare raw versus log1p target; inverse `expm1` returns VND. All nonpositive predictions clipped to 1 VND uniformly. Tuning uses pooled OOF MAE in VND; exact tie-break candidate ID. Report fold MAE std, not confidence intervals.
- Feature ablation compares fixed best learned-model hyperparameters on the same development folds, diagnostic only. Winner is selected from full-feature comparison (including baselines). Test metrics never choose winner. Subgroups: actual price bands, area bands, district, missing rooms; groups with n<30 flagged. Test permutation importance jointly permutes district+ward; diagnostics only, not causal.
- A single portal and day cannot support out-of-time, unseen-project or transaction-price generalization. The aggregate test MAE is not a prediction interval. Low-support and out-of-range inputs need warnings/manual price fallback.

## Artifacts

```
config/ml_protocol.json
src/modeling/{core,prepare,train_model,evaluate_model,predict}.py
scripts/verify_ml.py
tests/test_ml_evaluation.py
notebooks/modeling.ipynb
results/ml/split_assignments.csv
results/ml/split_summary.json
results/ml/cv_candidates.csv
results/ml/cv_folds.csv
results/ml/selection.json
results/ml/feature_ablation.csv
results/ml/ablation_folds.csv
results/ml/winner_oof_predictions.csv
results/ml/model_comparison.csv
results/ml/test_predictions.csv
results/ml/subgroup_metrics.csv
results/ml/largest_errors.csv
results/ml/permutation_importance.csv
results/ml/test_coverage.json
results/ml/evaluation_complete.json
results/figures/ml/*.png
models/best_model.joblib
models/model_metadata.json
reports/ml_evaluation.md
```

The notebook is a read-only presentation of generated results, not another trainer. Open it in VS Code, select the `.venv` kernel and Run All after evaluation. The upstream `.gitignore` ignores generated reports; explicitly add `reports/ml_evaluation.md` if committing. Keep raw data/other members' modules unchanged. Do not upload `.venv`, temporary files or secrets. Joblib loads executable Python objects: load only the group's trusted artifact and install the same library versions (see metadata).

## Member 6 handoff

```python
from src.modeling.predict import load_bundle, predict_price
model, meta = load_bundle()
# Use meta['locations'] to populate district → ward dropdowns; don't guess labels.
# The following example uses a known pair from development metadata.
district = next(iter(meta['locations']))
ward = next(iter(meta['locations'][district]))
result = predict_price(model, meta, area_m2=70,
    district_normalized=district, ward_normalized=ward,
    bedrooms=2, bathrooms=2)
print(result['price_vnd'])  # VND; not billions or millions
```

Use `st.cache_resource` for model load, `meta['locations']` for valid options and support counts. `predict_price` rejects unseen location pairs/overall out-of-range inputs with `ValueError`, returns warnings for low support, local area extrapolation and missing rooms. Provide manual price fallback. Display dataset version and MAE with its limitations. The model is fit on development only (not refit on test); do not silently use the holdout to train a different deployed artifact.

References: [scikit-learn common pitfalls](https://scikit-learn.org/stable/common_pitfalls.html), [GroupKFold](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html), [GroupShuffleSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupShuffleSplit.html), [model persistence](https://scikit-learn.org/stable/model_persistence.html); course L7 and L12.
