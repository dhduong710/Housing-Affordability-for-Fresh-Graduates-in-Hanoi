# Member 5 — Final model handover (06 December 2026)

## Decision and model paths
- Deployment default: M5-v2 LightGBM, log(price_vnd / 1e6 / area_m2), with inverse prediction exp(z) * area_m2 * 1e6. Five original input fields; native categorical and missing-value handling. Frozen hyperparameters from the exploratory CV winner `lgb_unit`.
- Original benchmark: M5-v1 Random Forest, `models/best_model.joblib` and `src/modeling/predict.py`. Do not replace or rename these artifacts; v1's code fingerprint includes all Python files under `src/modeling/`.
- Deployment model: `models/v2/lightgbm_model.txt` plus `models/v2/model_metadata.json`. New API: `src.modeling_v2.predict`. Native LightGBM model rather than a serialized Python object. No automatic switch between models.

## Evidence and scope
Frozen data release `dq-release-2026-12-03-v1`; 11,051 records; development 8,840, holdout 2,211; seed 4142; identical five folds. 13 new exploratory configurations plus saved v1 OOF. Recomputed all 14 overall and 70 fold metric rows against submitted predictions. No holdout in exploration. Minimum development OOF MAE selected `lgb_unit` (1.253617 billion VND, 12.76% below RF v1); weighted alternative was not selected due to the budget-threshold precision trade-off. The near-tie with `lgb_log` is not evidence of statistically significant superiority. Refitted v2 on development only; no holdout training. The original holdout had already been inspected before exploration. The v2 holdout scores are retrospective, not a new independent test, and may be optimistic. No further selection based on this holdout. Source QA remains provisional, single November 2026 listing snapshot, missing project and other detailed housing attributes. Asking price, not transaction price, not future price.

| Model | Development OOF MAE (bn VND) | Same-holdout MAE (bn VND) | Same-holdout RMSE (bn VND) | R2 | MAPE |
|---|---:|---:|---:|---:|---:|
| RF v1 | 1.4370 | 1.4032 | 3.7206 | 0.7507 | 15.274% |
| LightGBM v2 | 1.2536 | 1.2650 | 2.7426 | 0.8645 | 14.472% |

RF holdout numbers were the original evaluation; v2 values are retrospective on that same set. Low-price (<3bn) MAE on the same holdout: RF 515.4m; v2 444.8m, positive signed error still 362.2m for v2. Do not call R2 accuracy or interpret aggregate MAE as an interval.

## Reproduce on WSL
Keep the current v1 files, including `results/ml/test_predictions.csv`, and the exact four exploration files in `results/ml_exploration/`. The finalizer deliberately checks their SHA256 against the audited user submission; regenerated files with different serialization will require review, not editing hashes to bypass the gate.

```bash
source .venv/bin/activate
python -m pip install -r requirements-ml-v2.txt
python -m pip check
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 python -m src.modeling_v2.finalize --jobs 2
python -m unittest discover -s tests -p test_ml_v2.py -v
python -m src.modeling_v2.predict --area 70 --district 'Hà Đông' --ward 'Hà Đông mới' --bedrooms 2 --bathrooms 2
```
Expected six tests PASS; reference inference approximately 4.221bn VND. Generated `models/v2/` and `results/ml_v2/` belong to v2 only. No rerun of v1 or exploration is necessary. If rerunning exploration is required later, install `requirements-ml-exploration.txt` and use `scripts/explore_ml.py` from the earlier package; keep the original audited files separately.

## M6 integration contract
```python
from src.modeling_v2.predict import load_bundle, predict_price
model, meta = load_bundle()
result = predict_price(model, meta, area_m2=70,
    district_normalized='Hà Đông', ward_normalized='Hà Đông mới',
    bedrooms=2, bathrooms=2)
price_vnd = result['price_vnd']
```
Cache `load_bundle()` with `st.cache_resource`. Populate district/ward from `meta['locations']`, support counts and ranges from metadata. Bedrooms/bathrooms can be None; reject unknown pairs or invalid/out-of-range input and offer manual price entry. Always provide manual price override even with a supported input. Display warnings and dataset version. Display CV MAE separately from retrospective MAE; never present the latter as newly independent. `sensitivity_low_vnd` and `sensitivity_high_vnd` are OOF actual/predicted Q10/Q90 ratios within predicted-price bands, for scenario analysis only, not calibrated prediction intervals. Simulate base and low/high cases, not guaranteed buying dates or bank approvals. Use VND as unit throughout (convert only for display). No automatic application of advertised salary as net salary.

## Handover checklist
Commit new v2 code, requirements, tests, model text + metadata, exploration code + four audited result files, and v2 results + this README. Keep original v1 code, reports, metrics and model. Add README link to this file. Do not commit venv, tmp, ZIP archives, or cache. Verify on clean clone before merging M5, and have M6 use the v2 import explicitly. Upstream EDA/report should match release; do not edit upstream data from M5. A new independent snapshot is required for a stronger prospective evaluation.
