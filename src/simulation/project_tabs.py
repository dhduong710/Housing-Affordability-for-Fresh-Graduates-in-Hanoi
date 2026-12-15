"""Read-only content for the "Housing market" and "Price model" tabs of app.py.

Team plan U02: the app shows the EDA (Member 4) and ML (Member 5) results as they
were delivered. Nothing is recomputed here: figures are the PNG files in
results/figures/ and numbers come from the CSV/JSON files in results/ and
models/v2/model_metadata.json.
"""

import csv
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

# (file, caption) in the order of reports/eda_findings.md, section 2.
EDA_FIGURES = (
    ("housing_price_distribution.png", "H01. Asking price and price-per-m² distributions (including log scales)."),
    ("housing_district_prices.png", "H02. District median prices and IQR (at least 30 listings)."),
    ("housing_area_rooms.png", "H03. Area, bedrooms, bathrooms and prices."),
    ("housing_price_segments.png", "H04. Listing shares by price band (<3, 3–5, 5–10, ≥10 billion VND)."),
    ("housing_feature_analysis.png", "H05. Field completeness and correlations."),
    ("salary_sample_coverage.png", "S01. Job sample coverage and salary disclosure."),
    ("salary_distribution.png", "S02. Monthly advertised salary midpoints and range widths."),
    ("salary_occupation_groups.png", "S03. Median salaries by occupation group."),
)
HOUSING_FIGURES = EDA_FIGURES[:5]
SALARY_FIGURES = EDA_FIGURES[5:]

# Model inputs (README_ML_FINAL.md, M6 integration contract).
INPUT_SCHEMA = (
    ("area_m2", "Area (m²)", "required, within the development-data range"),
    ("district_normalized", "District", "required, supported by the model"),
    ("ward_normalized", "Ward / area", "required, district–ward pair must be supported"),
    ("bedrooms", "Bedrooms", "optional"),
    ("bathrooms", "Bathrooms", "optional"),
)

BAND_LABELS = {"lt3": "< 3 billion VND", "3to5": "3–5 billion VND", "5to10": "5–10 billion VND", "ge10": "≥ 10 billion VND"}
MODEL_LABELS = {"RF_v1": "RF v1", "LightGBM_v2": "LightGBM v2"}


def figure_path(name: str, root: Path = ROOT) -> Path:
    return root / "results" / "figures" / name


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _number(value: float, decimals: int) -> str:
    """1.2536 -> '1.254' (English decimal point)."""
    return f"{value:.{decimals}f}"


def _bn(value) -> str:
    """VND -> billions as text, 3 decimals (1253616999.5 -> '1.254')."""
    return _number(float(value) / 1e9, 3)


def model_facts(meta: dict) -> list:
    """[(label, value)] about the deployed model, from model_metadata.json."""
    cv = meta["cv_metrics"]
    retro = meta["retrospective_test_metrics"]
    low, high = meta["area_range_m2"]
    return [
        ("Model", meta["model_version"]),
        ("Library", f"LightGBM {meta['lightgbm_version']}"),
        ("Development rows", f"{meta['development_rows']:,}"),
        ("Valid area range", f"{low:g}–{high:g} m²"),
        ("CV MAE", f"{_bn(cv['mae_vnd'])} billion VND"),
        ("CV R²", _number(cv["r2"], 4)),
        ("Holdout MAE (retrospective)", f"{_bn(retro['mae_vnd'])} billion VND"),
        ("Holdout MAPE (retrospective)", f"{_number(retro['mape_pct'], 2)}%"),
    ]


def model_comparison_frame(root: Path = ROOT) -> pd.DataFrame:
    """RF v1 vs LightGBM v2: development CV MAE and the same (old) holdout.

    The v1 holdout numbers were the original evaluation; the v2 numbers are
    retrospective on the same holdout, which had already been looked at.
    """
    cv = {row["candidate"]: row for row in _read_csv(root / "results/ml_exploration/comparison.csv")}
    cv_mae = {"RF_v1": cv["v1_rf_log_saved"]["mae_vnd"], "LightGBM_v2": cv["lgb_unit"]["mae_vnd"]}
    rows = []
    for row in _read_csv(root / "results/ml_v2/retrospective_comparison.csv"):
        model = row["model"]
        rows.append(
            {
                "Model": MODEL_LABELS.get(model, model),
                "CV MAE (billion VND)": _bn(cv_mae[model]),
                "Holdout MAE (billion VND)": _bn(row["mae_vnd"]),
                "Holdout RMSE (billion VND)": _bn(row["rmse_vnd"]),
                "Holdout R²": _number(float(row["r2"]), 4),
                "Holdout MAPE (%)": _number(float(row["mape_pct"]), 2),
            }
        )
    return pd.DataFrame(rows)


def price_band_frame(root: Path = ROOT) -> pd.DataFrame:
    """MAE by price band on the same holdout, one column per model (billions VND)."""
    table = {}
    for row in _read_csv(root / "results/ml_v2/retrospective_price_bands.csv"):
        band = BAND_LABELS.get(row["band"], row["band"])
        entry = table.setdefault(band, {"Price band": band, "Listings": int(row["n"])})
        entry[f"MAE {MODEL_LABELS.get(row['model'], row['model'])} (billion VND)"] = _bn(row["mae_vnd"])
        if row["model"] == "LightGBM_v2":
            entry["Mean v2 bias (billion VND)"] = _bn(row["bias_vnd"])
    return pd.DataFrame(table.values())


def cv_candidates_frame(root: Path = ROOT) -> pd.DataFrame:
    """All configurations compared by 5-fold CV on the development set (lower MAE first)."""
    rows = [
        {
            "Configuration": row["candidate"],
            "CV MAE (billion VND)": _bn(row["mae_vnd"]),
            "CV R²": _number(float(row["r2"]), 4),
            "CV MAPE (%)": _number(float(row["mape_pct"]), 2),
            "_mae": float(row["mae_vnd"]),
        }
        for row in _read_csv(root / "results/ml_exploration/comparison.csv")
    ]
    rows.sort(key=lambda row: row.pop("_mae"))
    return pd.DataFrame(rows)


def winner(root: Path = ROOT) -> str:
    """Name of the configuration selected for deployment."""
    path = root / "results/ml_v2/deployment_selection.json"
    return json.loads(path.read_text(encoding="utf-8"))["winner"]
