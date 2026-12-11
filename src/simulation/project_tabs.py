"""Read-only content for the "Khám phá dữ liệu" and "ML & đánh giá" tabs of app.py.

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
    ("housing_price_distribution.png", "H01. Phân bố giá rao bán và đơn giá (có trục log)."),
    ("housing_district_prices.png", "H02. Giá trung vị và IQR theo quận (quận có ≥ 30 tin)."),
    ("housing_area_rooms.png", "H03. Diện tích, số phòng ngủ, số phòng tắm và giá."),
    ("housing_price_segments.png", "H04. Tỷ lệ tin theo nhóm giá (< 3, 3–5, 5–10, ≥ 10 tỷ)."),
    ("housing_feature_analysis.png", "H05. Độ đầy đủ của các trường và tương quan."),
    ("salary_sample_coverage.png", "S01. Mẫu tin tuyển dụng và tỷ lệ công bố lương."),
    ("salary_distribution.png", "S02. Lương quảng cáo (trung điểm theo tháng) và độ rộng khoảng."),
    ("salary_occupation_groups.png", "S03. Lương trung vị theo nhóm nghề."),
)
HOUSING_FIGURES = EDA_FIGURES[:5]
SALARY_FIGURES = EDA_FIGURES[5:]

# Model inputs (README_ML_FINAL.md, M6 integration contract).
INPUT_SCHEMA = (
    ("area_m2", "Diện tích (m²)", "bắt buộc, trong khoảng của dữ liệu phát triển"),
    ("district_normalized", "Quận/huyện", "bắt buộc, phải có trong mô hình"),
    ("ward_normalized", "Phường/khu vực", "bắt buộc, cặp quận–phường phải có trong mô hình"),
    ("bedrooms", "Số phòng ngủ", "có thể bỏ trống"),
    ("bathrooms", "Số phòng tắm", "có thể bỏ trống"),
)

BAND_LABELS = {"lt3": "< 3 tỷ", "3to5": "3–5 tỷ", "5to10": "5–10 tỷ", "ge10": "≥ 10 tỷ"}
MODEL_LABELS = {"RF_v1": "RF v1", "LightGBM_v2": "LightGBM v2"}


def figure_path(name: str, root: Path = ROOT) -> Path:
    return root / "results" / "figures" / name


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _vn(value: float, decimals: int) -> str:
    """1.2536 -> '1,254' (Vietnamese decimal comma)."""
    return f"{value:.{decimals}f}".replace(".", ",")


def _bn(value) -> str:
    """VND -> billions as text, 3 decimals (1253616999.5 -> '1,254')."""
    return _vn(float(value) / 1e9, 3)


def model_facts(meta: dict) -> list:
    """[(label, value)] about the deployed model, from model_metadata.json."""
    cv = meta["cv_metrics"]
    retro = meta["retrospective_test_metrics"]
    low, high = meta["area_range_m2"]
    return [
        ("Mô hình", meta["model_version"]),
        ("Thư viện", f"LightGBM {meta['lightgbm_version']}"),
        ("Dòng phát triển", f"{meta['development_rows']:,}".replace(",", ".")),
        ("Diện tích hợp lệ", f"{low:g}–{high:g} m²"),
        ("CV MAE", f"{_bn(cv['mae_vnd'])} tỷ"),
        ("CV R²", _vn(cv["r2"], 4)),
        ("Holdout MAE (hồi cứu)", f"{_bn(retro['mae_vnd'])} tỷ"),
        ("Holdout MAPE (hồi cứu)", f"{_vn(retro['mape_pct'], 2)}%"),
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
                "Mô hình": MODEL_LABELS.get(model, model),
                "CV MAE (tỷ)": _bn(cv_mae[model]),
                "Holdout MAE (tỷ)": _bn(row["mae_vnd"]),
                "Holdout RMSE (tỷ)": _bn(row["rmse_vnd"]),
                "Holdout R²": _vn(float(row["r2"]), 4),
                "Holdout MAPE (%)": _vn(float(row["mape_pct"]), 2),
            }
        )
    return pd.DataFrame(rows)


def price_band_frame(root: Path = ROOT) -> pd.DataFrame:
    """MAE by price band on the same holdout, one column per model (billions VND)."""
    table = {}
    for row in _read_csv(root / "results/ml_v2/retrospective_price_bands.csv"):
        band = BAND_LABELS.get(row["band"], row["band"])
        entry = table.setdefault(band, {"Nhóm giá": band, "Số tin": int(row["n"])})
        entry[f"MAE {MODEL_LABELS.get(row['model'], row['model'])} (tỷ)"] = _bn(row["mae_vnd"])
        if row["model"] == "LightGBM_v2":
            entry["Sai lệch TB v2 (tỷ)"] = _bn(row["bias_vnd"])
    return pd.DataFrame(table.values())


def cv_candidates_frame(root: Path = ROOT) -> pd.DataFrame:
    """All configurations compared by 5-fold CV on the development set (lower MAE first)."""
    rows = [
        {
            "Cấu hình": row["candidate"],
            "CV MAE (tỷ)": _bn(row["mae_vnd"]),
            "CV R²": _vn(float(row["r2"]), 4),
            "CV MAPE (%)": _vn(float(row["mape_pct"]), 2),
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
