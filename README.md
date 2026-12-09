# CareFlow AI — Adaptive Hospital Operations Intelligence

**v0.4.1 · Accessible operations workspace and isolated research demo**

Evidence-led. Human-supervised.

CareFlow AI is an independent healthcare operations intelligence platform for outpatient demand forecasting, anonymous queue workflows, evidence review and human-supervised operational planning using a synthetic digital twin. **Not a clinical system, live hospital feed, or production deployment.** Do not enter personal or medical data. The original HospitalOPD CSV and individual records are not bundled.

## Run on Windows (Python 3.11–3.13)

Extract the ZIP and open the project folder containing `app.py` and `requirements.txt` in VS Code. Use a supported 64-bit Python installation (the saved models were trained with Python 3.13). In PowerShell or Command Prompt:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Check `python --version` and `dir requirements.txt` before running setup. If a pinned package cannot be installed, check Python architecture, pip wheel compatibility and package-index access; do not silently change pinned ML dependencies. An existing compatible virtual environment can be reused.

Open http://127.0.0.1:8000. The saved models are bundled; no GPU, paid API or retraining required. Startup fits a small synthetic benchmark in memory and loads the three historical artifacts. The default anonymous demo creates a signed, four-hour browser session automatically. All six workspaces are accessible within that isolated session; other browsers cannot view or modify its queue. No demo keys are embedded or required in this mode. Private mode for trusted local use requires environment-provided staff and administrator access keys. Local API docs: http://127.0.0.1:8000/docs.

**Windows shortcut:** run `setup_windows.cmd` once and `start_windows.cmd` thereafter. If you already have a working environment from v0.3.1, reuse it without reinstalling: from the new folder run its interpreter, e.g. `..\CareFlow_AI_v031\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000 --workers 1`. Adjust the path to your actual environment. Do not copy a virtual environment between directories. For NumPy wheel discovery failures run `python -m pip debug --verbose` and compare supported tags with the official PyPI wheel, then try the original pinned package via `python -m pip --isolated install --no-cache-dir --index-url https://pypi.org/simple numpy==2.3.5`. Keep the exact ML pins. An existing working environment is preferable.

## Start here: a five-minute introduction

- **Overview:** select a weekday and hour to see expected recorded appointment counts and uncertainty. Choose a role-based shortcut to reach the appropriate workspace.
- **My visit:** create an anonymous practice token, save its private access code, and check the visit status. Use the same browser session for the demonstration.
- **Manage queue:** filter by service desk or status. Call the first waiting token, then finish service. The application moves the token to its next station. Refresh to see the current practice queue.
- **Plan staffing:** enter hypothetical demand and staffing, then compare plans. Results are simulated and require human review; nothing changes in an actual hospital.
- **Model lab / Evidence & safety:** inspect saved experiments, data limitations and technical model comparisons. The everyday workflows do not require technical knowledge.

The persistent practice-environment notice separates this demo from real hospital operations. Historical appointment starts are not confirmed physical arrivals, and prescription-delay estimates are not validated waiting times. All simulation service and staffing assumptions remain synthetic. No actual personal or medical information should be entered.

## Product demonstration walkthrough

1. **Overview:** show real historical appointment forecasts and uncertainty, select weekday and hour. Switch light/dark theme. The source contains 62,422 rows and 49,912 distinct appointments.
2. **Next-hour prediction:** use the example counts 24, 18, 12 (hypothetical), then adjust them. Explain that all three input hours must have completed. Send the result to the digital twin.
3. **Plan staffing (digital twin):** use recent-count or calendar demand as a constant hypothetical arrival rate, or choose manual 25/hour with 3 registration counters, 6 doctors and 1 pharmacy administrative counter. Compare fixed and optimized policies. 12 selection scenarios and 24 separate paired evaluation scenarios. Doctor staffing stays fixed; administrative roles assumed cross-trained. This is simulation, not a measured hospital improvement.
4. **My visit / Manage queue:** create an anonymous token, start service and complete it to advance stations. Track with the private access code.
5. **Model lab:** show the weighted ensemble leaderboard, validation folds, retrospective test metrics, tuning configurations and grouped permutation importance. Switch between demand and delay. Scroll to next-hour comparison. Evidence & safety page distinguishes the datasets and boundaries.

## Measured model results

All numbers are errors, not accuracy percentages. Lower MAE is better. Historical cohort is Sep 2025–Apr 6 2026. Two expanding validation folds: Sep–Oct train / Nov validation, then Sep–Nov train / Dec validation. Final refit Sep–Dec, interval calibration Jan, retrospective test Feb 1–Apr 6. This period was already examined in v0.2, so v0.3 does **not** provide a new independent test. Hyperparameters and blend weights are chosen by the mean validation-fold MAE, not final test error. Bounded Optuna TPE search: six trials per family. Calendar tasks each compare 15 candidates (7 fixed ML models, 2 baselines, 4 tuned variants, 2 blends). Next-hour task compares 10 candidates and 3 tuned families. Total Optuna trials = 66, each evaluated across two folds. Not exhaustive tuning.

| Task | Selected | Validation MAE | Retrospective MAE | Nominal 80% interval observed coverage |
|---|---|---:|---:|---:|
| Calendar appointment count | 75% tuned LightGBM + 25% tuned HGB | 3.038 | 4.536 | 70.6% |
| Delay proxy (minutes) | 50% tuned LightGBM + 25% tuned HGB + 25% weekday/hour median | 34.560 | 35.357 | 77.7% |
| Next-hour count | 50% tuned CatBoost + 25% tuned HGB + 25% tuned LightGBM | 2.802 | 3.500 | 75.1% |

Next-hour ensemble vs fixed calendar LightGBM, same 1,533 test hours: MAE 4.528 → 3.500 (22.7% reduction). Requires recent counts, so not directly interchangeable with a calendar-only predictor. Calendar demand ensemble is slightly worse than v0.2 selected LightGBM (4.522); delay improves from 36.619 to 35.357 minutes (3.45%). Some individual candidates had better test MAE than the validation-selected winners; this is disclosed in tables. Split-conformal residual intervals have imperfect empirical coverage and are not guaranteed under distribution shift.

Explainability uses grouped permutation importance on the retrospective test: related cyclic calendar features shuffled jointly, five repetitions. Not SHAP, not causal. The model lab lists selected ensemble weights and constituent hyperparameters. All trial scores are available in `artifacts/real_metrics.json`; next-hour parameters and blend weights in `artifacts/next_metrics.json`.

## Data and scope

Source: user-supplied HospitalOPD-noname.csv, candidate published dataset https://data.mendeley.com/datasets/j2hd2239dr/1. 62,422 raw rows; 49,912 distinct appointments; 39,442 unique patient IDs. 33,506 prescription orders with zero recorded duration, 49 negative; not valid consultation-duration labels. The delay target is first recorded prescription start minus appointment start (0–24h), not validated queue waiting time. Counts are recorded appointment starts, not confirmed physical arrivals. Earlier volume regime excluded; whole missing dates omitted, partial last day omitted. Zero counts on observed dates assume complete logs, unverified. Next-hour rows exclude missing lag hours. No external hospital validation, live feeds, actual staffing measurements or clinical outcome data.

The digital twin uses synthetic service distributions, hypothetical constant arrival rate and approved cross-training assumptions. Its result is illustrative. Do not infer actual waiting-time reductions from simulation or use it to make clinical triage decisions. No personal data should be entered. This release adds scoped anonymous access and bounded demo requests, not production identity management. Real deployment for healthcare operations still requires validated authentication, privacy/security assessment and pilot validation.

## Reproduce training

Source CSV not distributed. Use the original uploaded file with its audit hash. Saved models and metrics already supplied. To reproduce:

```powershell
.\.venv\Scripts\python.exe train_tuned.py "C:\path\to\HospitalOPD-noname.csv"
.\.venv\Scripts\python.exe train_next.py "C:\path\to\HospitalOPD-noname.csv"
.\.venv\Scripts\python.exe -m pytest -q
```

`train_real.py` is the v0.2 baseline script; running it overwrites current historical model files. `artifacts/v02_metrics.json` preserves the old results. `CF_TRIALS` can modify the calendar tuning budget for experiments; supplied benchmark used six. Only load trusted joblib files. Pinned library versions match the training environment (Python 3.13).

## Architecture and API

- Browser: responsive HTML/CSS/JavaScript, six workspaces, light/dark themes, native SVG charts.
- API: FastAPI serves the static application, historical inference, metrics and synthetic simulation.
- Operational storage: SQLite stores anonymous tokens and service transitions; `CAREFLOW_DB` overrides the database path.
- Intelligence: `real_engine.py` loads the saved calendar and next-hour models; `engine.py` implements the separate synthetic benchmark and resource-policy simulation.
- Training: `train_tuned.py` and `train_next.py` reproduce the saved experiments.

Key routes: `GET /api/health`, `GET /api/real/forecast`, `GET /api/real/profile`, `POST /api/real/next-hour`, `GET /api/real/metrics`, `GET /api/real/next-metrics`, `POST /api/simulate`, `POST /api/visits`, `GET /api/queue`. See `/docs` and `/openapi.json` for complete schemas and access requirements.

## Release and deployment

Read [DEPLOYMENT.md](DEPLOYMENT.md) before exposing the application. `docker compose up --build` starts a local container with a named SQLite volume and a loopback-only port. The public profile requires HTTPS, an exact origin and a random server-side session secret; it supports only isolated anonymous demo mode. Never enable public private mode or accept actual medical information.

## Implementation / verification

FastAPI + SQLite + responsive custom HTML/CSS/JS. No external CDN, charting or LLM API needed. Browser interface has Overview, My visit, Manage queue, Plan staffing, Model lab and Evidence & safety, dark/light themes and native SVG forecast charts with a table alternative. See `VERIFICATION.txt` for the v0.4.1 tests and file-integrity results. Original historical experiment artifacts and model files are preserved. The synthetic benchmark fits in memory without rewriting the bundled evidence. No public deployment has been performed. This is not a production-ready clinical or hospital information system.
