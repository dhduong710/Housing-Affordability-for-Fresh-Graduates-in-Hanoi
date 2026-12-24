# Housing Affordability for Fresh Graduates in Hanoi

**IT4142E · Data Science · School of Information and Communication Technology · Hanoi University of Science and Technology**

[Live demo](https://hust-hanoi-housing.streamlit.app/) · [Quick start](#quick-start) · [Results](#results) · [Reproduction guide](#reproduction-guide) · [Data dictionary](data_dictionary.md) · [Simulation report](reports/simulation_app.md)

## Abstract

How long might a recent graduate in Hanoi need to save for an apartment? We study this question using November 2026 apartment listings and job advertisements. A LightGBM model estimates the asking price of an apartment from its location, floor area and room counts. A monthly simulator then uses a household budget to estimate when the household can cover a down payment, meet a mortgage repayment test or buy outright.

Across 11,051 accepted apartment listings, the median asking price was **VND 6.40 billion**. Across 3,204 eligible job postings, the median midpoint of advertised salary ranges was **VND 13.5 million per month**. The two samples describe separate markets. Users supply take-home income because advertised pay may include bonuses or deductions that the postings do not specify.

## Quick start

The repository includes the trained model, configuration and figures. You can run the dashboard without collecting new data or training a model. Use Python 3.12 and run all commands from the repository root after cloning.

### Linux, macOS or WSL

```bash
git clone https://github.com/dhduong710/Housing-Affordability-for-Fresh-Graduates-in-Hanoi.git
cd Housing-Affordability-for-Fresh-Graduates-in-Hanoi
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r deploy/requirements.txt
python -m streamlit run deploy/streamlit_app.py
```

### Windows PowerShell

```powershell
git clone https://github.com/dhduong710/Housing-Affordability-for-Fresh-Graduates-in-Hanoi.git
cd Housing-Affordability-for-Fresh-Graduates-in-Hanoi
py -3.12 -m venv .venv
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m pip install -r deploy/requirements.txt
.\.venv\Scripts\python.exe -m streamlit run deploy/streamlit_app.py
```

Open [localhost:8501](http://localhost:8501) or the local URL printed in the terminal. Press **Ctrl+C** to stop the server. If the default branch does not yet contain the dashboard, run `git switch feature/cash-purchase-simulator` after cloning and before installation.

### Check your first run

In **Affordability**, select **Predicted price** and **Base**. Choose a 70 m² apartment in Hà Đông, ward *Hà Đông mới*, with two bedrooms and two bathrooms. Set monthly income to 25, expenses to 10 and savings to 200, all in millions of VND. Keep the other defaults and select **Check affordability**.

| Expected output | Reference value |
|---|---:|
| Estimated asking price | VND 4.22 billion |
| Monthly surplus | VND 15 million |
| Minimum down payment available | 5 years 3 months |
| Mortgage repayment criteria met | 10 years 11 months |
| Cash purchase possible | 14 years 7 months |

This example uses an illustrative household budget. The gap between the first two milestones shows why saving the deposit alone may be insufficient. The household must also be able to cover the peak loan payment. To isolate the effect of the budget, select **Your price** and hold the apartment price fixed across scenarios.

## Results

### Housing and employment

| Source | Raw records | Analysis sample | Median |
|---|---:|---:|---:|
| [Batdongsan.com.vn](reports/housing_collection.md) | 15,723 | 11,051 accepted apartment listings | VND 75.71 million/m² |
| [TopCV](reports/jobs_collection.md) | 17,131 | 3,204 positive, closed monthly salary ranges | VND 13.50 million/month |

Of the 4,348 postings that mention Hanoi and have an experience range overlapping 0–12 months, 3,493 disclose a numeric salary. The final salary sample requires two positive, comparable monthly bounds. The broader cleaned salary file contains 5,873 rows across experience levels.

![Median apartment asking prices and prices per square metre by district, with interquartile ranges](results/figures/housing_district_prices.png)

*Districts with at least 30 accepted listings. The bars show variation across listings. Differences in apartment size and composition can affect district medians.* [Full exploratory analysis](reports/eda_findings.md)

### Asking-price prediction

We use 8,840 development listings and 2,211 held-out listings. The split keeps suspected duplicate groups together. Model selection minimizes mean absolute error (MAE) on out-of-fold predictions from five development folds. All price errors below are in **billions of VND**.

| Model | Development MAE | Holdout MAE | Holdout RMSE | Holdout R² | Holdout MAPE |
|---|---:|---:|---:|---:|---:|
| Random Forest v1 | 1.4370 | 1.4032 | 3.7206 | 0.7507 | 15.27% |
| **LightGBM v2** | **1.2536** | **1.2650** | **2.7426** | **0.8645** | **14.47%** |

LightGBM reduced development MAE by **12.76%** relative to Random Forest. The team had already examined the holdout during v1 evaluation, so the v2 holdout comparison is retrospective. An independent assessment would require a new sample.

For the 151 holdout listings below VND 3 billion, LightGBM overestimated prices by VND 362 million on average. This matters for graduates considering less expensive apartments. The dashboard lets users substitute an observed asking price to see how the simulated timeline changes.

[Development comparison](results/ml_exploration/comparison.csv) · [Holdout metrics](results/ml_v2/retrospective_comparison.csv) · [Errors by price band](results/ml_v2/retrospective_price_bands.csv)

## Method

### Price model

The model takes floor area, district, ward, bedroom count and bathroom count. It combines district and ward into a location key. For asking price $P$ in VND and floor area $A$ in m², the training target and inverse transformation are

$$
z = \log\left(\frac{P}{10^6 A}\right), \qquad
\widehat{P} = 10^6 A \exp(\widehat{z}).
$$

The model estimates an advertised price at the collection date. The simulator handles future price growth separately. Salary records, listing text and advertised unit prices are excluded from the model inputs.

### Purchase simulation

At month $t$, let $S_t$ denote savings, $I_t$ take-home income, $E_t$ living expenses and $P_t$ the apartment price. With annual savings rate $r_s$ and annual price growth $g_p$, the simulator updates balances monthly.

$$
S_t = S_{t-1} + \max(S_{t-1},0)\frac{r_s}{12} + I_t - E_t,
\qquad P_t = P_0(1+g_p)^{t/12}.
$$

Income and expenses change annually. The simulator checks three milestones starting at month zero, allowing for purchase fees and a cash reserve.

| Milestone | First month that satisfies the condition |
|---|---|
| Down payment | Available savings cover the minimum down payment. |
| Mortgage | The down payment is available, the peak payment fits the debt-to-income limit and the monthly budget retains the required buffer. |
| Cash purchase | Savings cover the entire price, fees and reserve. |

The default repayment rule uses all available savings after fees and reserve to minimize the loan. Conservative, Base and Optimistic scenarios vary several assumptions together. Their price bounds illustrate sensitivity and have no calibrated probability coverage. A missed milestone applies only to the selected horizon.

[Scenario parameters and sources](config/simulation_scenarios.csv) · [Repayment formulas](src/simulation/README.md) · [Worked examples](reports/simulation_app.md)

## Reproduction guide

The commands below use Bash on Linux or WSL. Run them in the activated environment from Quick start. For strict verification of the saved v1 environment, use **Python 3.12.4** as specified in [.python-version](.python-version). Record the commit with `git rev-parse HEAD` when reporting results.

### 1. Run inference with the released model

Only the dashboard dependencies are needed for this step.

```bash
python -m src.modeling_v2.predict --area 70 --district 'Hà Đông' \
  --ward 'Hà Đông mới' --bedrooms 2 --bathrooms 2
```

Expected output includes `model_version` equal to `M5-v2` and `price_vnd` near **4,220,589,922**. The [model metadata](models/v2/model_metadata.json) records supported locations and input ranges.

### 2. Install research dependencies and run tests

```bash
python -m pip install -r requirements.txt -r requirements-ml.txt \
  -r requirements-ml-v2.txt -r requirements-app.txt
python -m pip check
python -m unittest discover -s tests -t . -v
```

The default suite skips two browser tests. With Google Chrome installed, run them separately against local fixtures.

```bash
RUN_BROWSER_TESTS=1 python -m unittest tests.collection.test_browser_pagination -v
```

### 3. Rebuild the datasets and figures

Use a clean working copy for the remaining steps. The pipeline regenerates processed files and reports, notebook execution updates saved outputs, and refitting writes model artifacts.

```bash
python -m src.preprocessing.run_pipeline
python -m src.preprocessing.validate_data
python -c "from nbclient.cli import main; main()" --inplace --timeout=180 \
  notebooks/housing_eda.ipynb notebooks/salary_eda.ipynb
```

The archived inputs live under [data/raw](data/raw). Release `dq-release-2026-12-03-v1` should produce **11,051 housing rows** and **5,873 salary rows**. Expect the validator to report `"passed": true`. Check [dataset_manifest.json](data/processed/dataset_manifest.json) for provenance and [results/figures](results/figures) for regenerated charts.

The pipeline checks the hashes of the source files, code and policies. If a check fails, compare your checkout with the recorded release before changing anything. Spreadsheet editors can alter CSV encoding or line endings. A fresh crawl creates a different sample and requires a new dataset version.

### 4. Verify the benchmark and refit LightGBM

```bash
python -m scripts.verify_ml
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 python -m src.modeling_v2.finalize --jobs 2
python -m unittest tests.test_ml_v2 -v
```

The verifier checks the saved Random Forest run, including split assignments, folds and predictions. The finalizer checks the archived exploration files, fits the selected LightGBM configuration on the development set and evaluates it on the original holdout. Inspect [verification.json](results/ml_v2/verification.json) and [models/v2](models/v2) after the run.

### 5. Optional full model search

The training script stops if it finds a completed evaluation. Run the search in a fresh directory with only the code, configuration and source data below. Your original results remain intact. The finalizer expects the exact audited files in `results/ml_exploration/`. Re-running the search can change file hashes even when rounded metrics agree.

```bash
run_dir=$(mktemp -d)
echo "Experiment directory: $run_dir"
cp -R config data src scripts requirements-ml-exploration.txt "$run_dir/"
cd "$run_dir" || exit 1
python -m src.modeling.prepare
python -m src.modeling.train_model --jobs 4
python -m src.modeling.evaluate_model --jobs 4
python -m pip install -r requirements-ml-exploration.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 python scripts/explore_ml.py --jobs 2
cd -
```

See the [benchmark protocol](README_ML.md), [exploration notes](README_ML_EXPLORATION.md) and [final model report](README_ML_FINAL.md) for the experimental design and artifact checks.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Missing LightGBM or Altair | Activate the environment used for installation and run `python -m pip install -r deploy/requirements.txt`. |
| LightGBM reports a missing `libgomp.so.1` on Ubuntu | Install the OpenMP runtime with `sudo apt-get install libgomp1`. |
| WSL prints a `gio` warning after starting Streamlit | Open the local URL manually in your Windows browser. |
| `Fingerprint changed` during v1 verification | Compare Python and library versions with the environment recorded in `results/ml/selection.json`. Check the code and data hashes as well. |

For Streamlit Community Cloud, select `deploy/streamlit_app.py` as the entrypoint and Python 3.12. The [deployment requirements](deploy/requirements.txt) contain the dashboard dependencies. The root requirements alone do not include the full dashboard environment.

## Repository guide

| Path | Contents |
|---|---|
| [app.py](app.py) and [deploy/](deploy/) | Dashboard, Community Cloud entrypoint and minimal dependencies |
| [config/](config/) | Cleaning policies, ML protocol and financial assumptions |
| [data/](data/) and [notebooks/](notebooks/) | Archived inputs, processed datasets and exploratory analysis |
| [src/collection/](src/collection/) and [src/preprocessing/](src/preprocessing/) | Source parsers, cleaning, grouping and validation |
| [src/modeling/](src/modeling/) and [src/modeling_v2/](src/modeling_v2/) | Random Forest benchmark and LightGBM deployment model |
| [src/simulation/](src/simulation/) | Savings, mortgage schedules, scenarios and dashboard helpers |
| [models/](models/), [results/](results/) and [reports/](reports/) | Trained models, predictions, figures and technical reports |
| [scripts/](scripts/) and [tests/](tests/) | Experiment runners, verification scripts and automated tests |

## Limitations

Each market is represented by one portal in November 2026. Listing IDs may refer to the same physical apartment or vacancy, and manual source verification remains incomplete. Results describe the observed postings. Actual transaction prices and graduate take-home earnings may differ.

The mortgage test uses income and expenses at the purchase month and the peak payment over the loan term. It excludes post-purchase household cash flows, credit approval and costs beyond the configured fee. Treat the dates as scenario results, not financial advice.
