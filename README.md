# CareFlow AI — Adaptive Hospital Operations Intelligence

**[Download the synthetic-only release (v0.4.2-synthetic)](https://github.com/Akash-MP19/CareFlow-ai/releases/tag/v0.4.2-synthetic)**

[Live Demo](https://careflow-ai-0frm.onrender.com/)

**v0.4.1 · Accessible operations workspace and isolated research demo**

Evidence-led. Human-supervised.

CareFlow AI is an independent healthcare operations intelligence platform for outpatient demand forecasting, anonymous queue workflows, evidence review, and human-supervised operational planning using a synthetic digital twin. **Not a clinical system, live hospital feed, or production deployment.** Do not enter personal or medical data. The original `HospitalOPD` CSV and individual patient records are not included in this repository.

---

## Try the staffing simulator (one synthetic scenario)

This reproducible example tests whether shifting one administrative counter from registration to the pharmacy desk reduces simulated queue wait time while keeping doctor staffing fixed. **All numbers below are from a single synthetic discrete-event scenario — not measured hospital savings or clinical guidance.** It does not require the historical CSV or the bundled `.joblib` models to run.

**First time here?** Complete [Quick start](#quick-start) (or run `setup_windows.cmd`) first to create `.venv` and install dependencies.

**Start the server locally (Windows PowerShell, from repo root):**

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

**Run via API (PowerShell, separate window):**

```powershell
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/session" -WebSession $session | Out-Null
$body = @{
  demand_source = "manual"
  rate          = 25
  hours         = 4
  registration  = 3
  doctors       = 6
  pharmacy      = 1
  extra         = 0
  dow           = 0
  hour          = 10
} | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/simulate" -Method Post -WebSession $session -ContentType "application/json" -Body $body
```

**Or run via UI:** Open `http://127.0.0.1:8000`, select **Plan staffing**, keep the defaults (**Enter expected demand**, `25` arrivals/hour, `4` operating hours, `3` registration counters, `6` doctors, `1` pharmacy desk counter, `0` extra staff), and click **Compare staffing plans**.

**Expected output (synthetic, paired seeds `0–11` for selection and `100–123` for evaluation; matches `artifacts/demo_simulation.json` numeric values):**

| Metric | Baseline | Optimized | Change |
|---|---:|---:|---:|
| Counter / doctor allocation (`[reg, doctors, pharmacy]`) | `[3, 6, 1]` | `[2, 6, 2]` | 1 counter shifted; doctors fixed at `6` |
| Simulated mean total wait | `70.97 min` | `12.93 min` | `-81.78%` |
| Simulated mean P90 wait (across 24 runs) | `173.06 min` | `25.66 min` | `-147.40 min` |
| Mean completed by close (of `96.96` mean arrivals) | `60.58` | `82.75` | `+22.17` |

- **What changed:** Reallocating one cross-trained administrative counter from registration to the pharmacy desk relieves the pharmacy bottleneck (stage wait `96.09 min` → `5.59 min`) while slightly increasing registration wait (`0.82 min` → `6.66 min`).
- **Provenance note:** Uses service times from the in-memory synthetic model `engine.forecast(0, 10)` (`[4.4, 13.0, 6.6]` minutes). Every numeric field in `artifacts/demo_simulation.json` reproduces identically (the saved file's `constraints` text omits the phrase `(up to approved budget)` added later in `engine.py`).
- **Runs without historical models:** If `real_arrival.joblib`, `real_delay.joblib`, or `next_hour.joblib` are absent, startup still succeeds for synthetic forecasting, queue workflows, and `demand_source="manual"` simulations. `/api/health` reports `historical_models_available: false`, and historical endpoints return `503`.

**Report a problem:** Open an issue at <https://github.com/Akash-MP19/CareFlow-ai/issues> with the release tag or commit (`git rev-parse --short HEAD`; note that this example and the missing-model fallback postdate `v0.4.1`), your synthetic inputs, the expected result, and the actual result. **Do not include personal or medical data.**

---

## Quick start

### Clone the repository

```bash
git clone https://github.com/Akash-MP19/CareFlow-ai.git
cd CareFlow-ai
```

### Run on Windows (Python 3.12 x64 verified; 3.11 / 3.13 unverified)

`setup_windows.cmd` accepts Python 3.11–3.13 (64-bit) and saved models were trained with Python 3.13.5 (x64), but only Windows x64 Python `3.12.10` is verified here. In PowerShell or Command Prompt:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

**Windows shortcut:** run `setup_windows.cmd` once to create `.venv` and install dependencies, then run `start_windows.cmd` to start the server.

> [!NOTE]
> Check `python --version` and `dir requirements.txt` before running setup. Do not silently alter the pinned ML dependencies in `requirements.txt`. If NumPy wheel discovery fails on Windows, check `python -m pip debug --verbose` and install the pinned package directly via `python -m pip --isolated install --no-cache-dir --index-url https://pypi.org/simple numpy==2.3.5`.

### Run with Docker

```bash
docker compose up --build
```

Then open **http://127.0.0.1:8000** (interactive local API docs at **http://127.0.0.1:8000/docs**).

- Saved model artifacts are bundled in `artifacts/` — no GPU, paid API, or retraining is required.
- Startup fits a small synthetic benchmark in memory (`engine.py`) and loads the three historical model artifacts (`real_engine.py`).
- Default mode is an isolated anonymous browser demo with a signed 4-hour `HttpOnly`, `SameSite=Strict` session cookie (`cf_demo`). All six workspaces are accessible within that isolated session; separate browsers cannot view or modify each other's queue.
- Optional **private mode** (`CAREFLOW_MODE=private`) for trusted localhost use requires environment-provided `CAREFLOW_STAFF_TOKEN` and `CAREFLOW_ADMIN_TOKEN` (minimum 24 characters each, distinct).

### Installation and verification status

| Environment / Path | Status | Evidence / Notes |
|---|---|---|
| **Windows x64, Python 3.12.10** (fresh venv & `.venv`) | **Locally verified** | Fresh scratch venv installed from `requirements.txt` + `pip check`, startup, `/api/real/forecast`, and synthetic `/api/simulate` passed; existing `.venv` also passed `compileall`, `node --check static/app.js`, and `pytest -q` (`26 passed`). |
| **Ubuntu (`ubuntu-latest`), Python 3.12** | **Passing CI** | [Run `51819409781`](https://github.com/Akash-MP19/CareFlow-ai/actions/runs/51819409781) passed (`1m9s`) on commit `d4644d4` via `.github/workflows/verify.yml` (`pip install -r requirements.txt`, `pip check`, `compileall`, `node --check static/app.js`, `pytest -q`). Ubuntu CI does **not** verify Windows. |
| **Windows x64, Python 3.11 / 3.13** | **Unverified** | Listed in `setup_windows.cmd` (models trained on Python `3.13.5` per `artifacts/v02_metrics.json`), not locally tested in this session. |
| **Docker Compose** (`docker compose up --build`) | **Verified locally** | A clean Compose build started successfully. The health endpoint reported historical models available, and the default synthetic scenario returned 3/6/1 to 2/6/2 with an 81.78% reduction in simulated mean wait. |
| **Hosted live demo** (<https://careflow-ai-0frm.onrender.com/>) | **Verified in browser and API** | Default synthetic staffing scenario returned 3/6/1 to 2/6/2 and an 81.78% reduction in simulated mean wait (70.97 to 12.93 minutes). |

---

## Workspaces (five-minute walkthrough)

1. **Overview:** Select a weekday and hour to view historical appointment-demand forecasts and 80% split-conformal intervals across a 24-hour profile. Switch light/dark themes or inspect the accessible data table.
2. **Next-hour prediction:** Enter appointment counts from the three immediately preceding completed hours (e.g., hypothetical counts `24, 18, 12`) to predict the upcoming hour and optionally send that rate to the staffing planner.
3. **Plan staffing (digital twin):** Evaluate hypothetical arrival rates (manual, calendar pattern, or next-hour forecast) against registration, doctor, and administrative pharmacy counters. Compares baseline vs. optimized counter allocations across 12 selection scenarios and 24 paired evaluation scenarios. Doctor count stays fixed; administrative counter roles are assumed cross-trained.
4. **My visit:** Issue an anonymous practice token (`CF-...`) with a private access code (stored as a SHA-256 digest) and track visit progress.
5. **Manage queue:** Filter by service desk or status, start the earliest waiting token (FCFS), and complete service to advance stations.
6. **Model lab & Evidence & safety:** Inspect the validation leaderboard, Optuna hyperparameters, ensemble weights, grouped permutation importance, next-hour comparison, dataset quality audit, and system safety boundaries.

The persistent practice-environment notice separates this prototype from real hospital operations. Historical appointment starts are not confirmed physical arrivals, prescription-delay estimates are not validated clinical waiting times, and simulation service assumptions remain synthetic.

---

## Measured model results

All metrics below are **errors** (lower MAE/RMSE is better), preserved in `artifacts/real_metrics.json` and `artifacts/next_metrics.json`.

- **Historical cohort:** Sep 2025 – Apr 6, 2026 (`62,422` raw rows, `49,912` unique appointments, `39,442` unique patient IDs).
- **Validation & test split:** Two expanding chronological folds — Fold 1 (Sep–Oct train / Nov validate) and Fold 2 (Sep–Nov train / Dec validate). Final refit on Sep–Dec, split-conformal interval calibration on Jan 2026, retrospective test on Feb 1 – Apr 6, 2026. Because this test window was already examined in v0.2, v0.3/v0.4 does **not** provide a fresh independent external test.
- **Model selection:** Hyperparameters and blend weights are selected strictly by mean validation-fold MAE, using bounded Optuna TPE search (`6` trials per family, `66` total trials across two folds).
  - Calendar tasks compare **15 candidates** (7 fixed ML models, 2 baselines, 4 tuned variants, 2 ensembles).
  - Next-hour task compares **10 candidates** across 3 tuned lag-model families and baselines.

| Task | Selected model / ensemble | Validation MAE | Retrospective Test MAE | Test RMSE | Nominal 80% interval coverage |
|---|---|---:|---:|---:|---:|
| **Calendar appointment count** | 75% Tuned LightGBM + 25% Tuned HGB | `3.038` | `4.536` | `8.140` | `70.6%` (`±4.860`) |
| **Delay proxy (minutes)** | 50% Tuned LightGBM + 25% Tuned HGB + 25% weekday/hour median | `34.560` | `35.357` | `90.767` | `77.7%` (`±40.573`) |
| **Next-hour count (with 3 lags)** | 50% Tuned CatBoost + 25% Tuned HGB + 25% Tuned LightGBM | `2.802` | `3.500` | `6.167` | `75.1%` (`±4.619`) |

- **Next-hour gain:** On the identical `1,533` retrospective test hours, the lag ensemble reduces MAE from `4.528` (fixed calendar LightGBM) to `3.500` (**22.7% reduction**). Because it requires three completed recent hourly counts, it is not directly interchangeable with a calendar-only predictor.
- **Comparison vs. v0.2 (`artifacts/v02_metrics.json`):** Calendar demand ensemble MAE is slightly higher than v0.2 fixed LightGBM (`4.536` vs `4.522`), while delay proxy MAE improves from `36.619` to `35.357` minutes (`3.45%` reduction). Individual candidates with lower test MAE than the validation-selected winner are transparently reported in the model lab tables.
- **Uncertainty & explainability:** Split-conformal residual intervals have imperfect empirical coverage and are not guaranteed under distribution shift. Feature importance uses grouped permutation importance on the retrospective test (`5` repetitions, cyclic calendar features shuffled jointly — not SHAP and not causal).

### Synthetic benchmark (`engine.py` / `artifacts/metrics.json`)

Generated deterministically (`seed=42`) over `180` operating days (Days 0–125 train, 126–152 calibration, 153–179 test) for the discrete-event simulator:

- **Synthetic arrivals:** MAE `3.532` (baseline `3.572`), RMSE `4.365`, 80% interval coverage `73.1%`.
- **Synthetic service durations:** MAE `3.018` (baseline `2.992`), RMSE `4.239`, 80% interval coverage `79.2%`.

---

## Data scope and limitations

- **Source reference:** User-supplied `HospitalOPD-noname.csv` (candidate published dataset: <https://data.mendeley.com/datasets/j2hd2239dr/1>). Not redistributed in this repository.
- **Audit findings (`artifacts/real_audit.json`):** `33,506` prescription orders have zero recorded duration and `49` are negative, so order duration is not a valid consultation-duration label. Delay is defined as first recorded prescription start minus appointment start (restricted to `0–1440` minutes), not validated queue waiting time. Counts reflect recorded appointment starts, not confirmed physical arrivals.
- **Missingness & exclusions:** Earlier volume regime excluded; wholly missing dates and the partial final day omitted; zero-count hours on observed dates assume complete logs (unverified); next-hour rows exclude missing lag hours.
- **Digital twin boundaries:** Uses synthetic gamma/exponential service and arrival processes, constant hypothetical arrival rates, and cross-trained administrative counter assumptions. Simulation output is illustrative only and must not be used for clinical triage or real hospital staffing without external validation, privacy/security review, and pilot testing.

---

## Reproduce model training

The source CSV is not distributed. To reproduce training locally with the original audited CSV (`sha256` verified against `artifacts/real_audit.json`):

```powershell
.\.venv\Scripts\python.exe train_tuned.py "C:\path\to\HospitalOPD-noname.csv"
.\.venv\Scripts\python.exe train_next.py "C:\path\to\HospitalOPD-noname.csv"
.\.venv\Scripts\python.exe -m pytest -q
```

- `train_real.py` is the v0.2 baseline script (`artifacts/v02_metrics.json` preserves those baseline numbers).
- `CF_TRIALS` overrides the Optuna trial budget per family (default `6`).
- Only load trusted `.joblib` artifacts, and keep pinned ML package versions matching the training environment.

---

## Repository structure

```text
CareFlow-ai/
├── app.py                     # FastAPI server, API routes, security headers, SQLite queue state
├── security.py                # HMAC-signed demo sessions, private key auth, rate limiting, concurrency guard
├── engine.py                  # Synthetic operational ML benchmark & discrete-event digital twin simulator
├── real_engine.py             # Historical calendar, delay-proxy, and next-hour lag model inference
├── train_real.py              # v0.2 chronological baseline selection script
├── train_tuned.py             # Optuna TPE tuning, weighted ensemble blending & permutation importance
├── train_next.py              # Adaptive next-hour lag forecasting training pipeline
├── audit_public_data.py       # Standalone OPD event-log audit CLI utility
├── requirements.txt           # Pinned Python/ML dependencies
├── static/                    # Responsive HTML/CSS/JS frontend (6 workspaces, light/dark themes, SVG charts)
├── artifacts/                 # Pre-trained .joblib models, audit summary, benchmark & simulation JSONs
├── data/
│   └── synthetic_arrivals.csv # Synthetic arrival data (local SQLite DBs excluded via .gitignore)
├── tests/                     # Automated API, simulation, and security isolation test suites
├── .github/workflows/verify.yml # CI check (pip check, compileall, node --check, pytest)
├── Dockerfile                 # Non-root container image (UID/GID 10001)
├── compose.yaml               # Local Docker Compose setup with read-only rootfs and /state volume
├── .env.example               # Example environment configuration
├── DEPLOYMENT.md              # Local, Docker, and public HTTPS deployment checklist
└── VERIFICATION.txt           # Release verification log and artifact SHA-256 inventory
```

---

## Key API routes

| Method & Route | Description |
|---|---|
| `GET /api/health` | Health and access-mode status check |
| `GET /api/session` | Initialize/verify isolated demo browser session cookie |
| `GET /api/forecast` | Synthetic arrival & service duration forecast |
| `GET /api/real/forecast` | Historical calendar appointment & delay-proxy forecast |
| `GET /api/real/profile` | 24-hour historical appointment profile by weekday |
| `POST /api/real/next-hour` | Adaptive next-hour forecast from 3 completed hourly counts |
| `GET /api/real/metrics` | Historical benchmark, tuning, and feature-importance metrics |
| `GET /api/real/next-metrics` | Next-hour benchmark and lag-model comparison |
| `POST /api/simulate` | Run discrete-event staffing optimization simulation |
| `POST /api/visits` | Issue an anonymous practice visit token and access code |
| `GET /api/visits/{token}` | Check visit station and queue position (requires `X-Visit-Code`) |
| `GET /api/queue` | List session-scoped queue visits |
| `POST /api/visits/{token}/transition` | Advance visit (`start` / `complete`) in FCFS order |
| `GET /api/audit` | Recent session-scoped queue event log |

Complete OpenAPI schemas are available locally at `/docs` and `/openapi.json` (automatically disabled when `CAREFLOW_PUBLIC=1`).

---

## Licensing and provenance

> [!IMPORTANT]
> The [MIT License](LICENSE) covers the original CareFlow code. Copyright (c) 2026 Akash MP. All CSV files and trained model artifacts are outside the scope of this code license.

| Asset | In repo? | Source / generation | Confirmed reuse terms / status |
|---|---|---|---|
| **Original code** (`app.py`, `security.py`, `engine.py`, `real_engine.py`, `train_*.py`, `audit_public_data.py`, `static/`, `tests/`, scripts) | Yes | Authored in `Akash-MP19/CareFlow-ai` | [MIT License](LICENSE), copyright (c) 2026 Akash MP. |
| **`data/synthetic_arrivals.csv`** (`1,440` rows) | Yes | Deterministically generated by `engine.generate()[0]` (`seed=42`, verified identical to CSV) | Excluded from the code license. No separate reuse license specified. |
| **Historical training CSV** (`HospitalOPD-noname.csv`, SHA-256 in `artifacts/real_audit.json`) | **No** | User-supplied CSV. README/UI reference <https://data.mendeley.com/datasets/j2hd2239dr/1> as a **candidate match** (the published record lists CC BY 4.0, 62,422 rows, and April 2024 through April 2026; the CSV in the locally downloaded HospitalOPD archive matches the audited SHA-256, and its download metadata points to Mendeley. The exact published version has not been independently matched by hash) | **Unresolved / not redistributed.** Verify exact origin and dataset license before any redistribution. |
| **`artifacts/real_arrival.joblib`** (`181,480` bytes) | Yes | Trained on the historical CSV via `train_tuned.py` (`Validation-weighted ensemble`) | **Requires maintainer confirmation** of redistribution rights given upstream CSV provenance uncertainty. |
| **`artifacts/real_delay.joblib`** (`249,409` bytes) | Yes | Trained on the historical CSV via `train_tuned.py` (`Validation-weighted ensemble`) | **Requires maintainer confirmation** of redistribution rights given upstream CSV provenance uncertainty. |
| **`artifacts/next_hour.joblib`** (`186,475` bytes) | Yes | Trained on the historical CSV via `train_next.py` (`Weighted lag ensemble`) | **Requires maintainer confirmation** of redistribution rights given upstream CSV provenance uncertainty. |

All existing assets remain in place for maintainer review. Even if historical `.joblib` files are omitted, the synthetic simulator and anonymous queue workflows continue to start and run (see *Try the staffing simulator* above).

---

## Verification and deployment

- **Automated tests:** `python -m pytest -q` passes **26 tests** across `tests/test_app.py` and `tests/test_security.py` (including `test_synthetic_without_historical_models`), alongside Python bytecode compilation (`python -m compileall -q`) and JavaScript syntax verification (`node --check static/app.js`).
- **CI workflow:** Configured in `.github/workflows/verify.yml` (Python 3.12 on `ubuntu-latest`); latest verified passing run is [Run `51819409781`](https://github.com/Akash-MP19/CareFlow-ai/actions/runs/51819409781) on commit `d4644d4`.
- **Deployment:** Read [DEPLOYMENT.md](DEPLOYMENT.md) before exposing the service. Public deployment requires HTTPS, an exact `CAREFLOW_ORIGIN`, and a random 32+ character `CAREFLOW_SESSION_SECRET`, and supports isolated anonymous demo mode only. See [VERIFICATION.txt](VERIFICATION.txt) for detailed release verification notes and artifact integrity hashes.
