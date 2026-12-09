# Indian Stock Market Prediction System

> **Version:** `1.6.0` (Release Audit Candidate `v1.0`)<br>
> **Architecture:** FastAPI + Static HTML/CSS/Vanilla JS + SQLite + XGBoost / LightGBM + Local Ollama (`gemma3:12b`)<br>
> **Philosophy:** `PREDICT → EXPLAIN → VERIFY → EVALUATE → IMPROVE`

---

## Financial & Educational Disclaimer

**This platform is for educational and informational purposes only. It does not provide investment advice, financial advice, or recommendations to buy or sell securities. AI-generated predictions are estimates based on available data and may be inaccurate. Past performance does not guarantee future results. Always conduct your own research and consult a qualified financial professional before making investment decisions.**

> *Short Prediction Warning:* AI predictions are directional estimates, not guaranteed outcomes. Not financial advice. For educational purposes only.

---

## 1. Project Overview

The **Indian Stock Market Prediction System** is a local-first research and decision-support web platform for analyzing Indian equities and NSE benchmark indices. It combines quantitative machine-learning direction classifiers (`XGBoost` and `LightGBM`), domain technical indicators, live financial news/macro event feeds, optional contextual reasoning via local Ollama (`gemma3:12b`), and an immutable SQLite audit log for recording forecasts before market outcomes occur.

Key chart and prediction integrity boundaries:
- **Actual Price:** Historical daily closing prices (left `₹` axis) from verified market-data adapters.
- **Historical AI Probability:** Logged out-of-sample model probabilities plotted strictly on a separate `0–100%` secondary axis (never converted into artificial stock prices).
- **Historical AI Direction:** Logged `UP` / `DOWN` markers aligned to target trading sessions, with realized outcome comparisons when verified.
- **Latest AI Direction Forecast:** Next-session directional signal (`UP` / `DOWN`) and probability from the instrument-specific classifier.
- **Numerical Price Forecast:** Explicitly shown as `Unavailable` — no validated numerical price-regression model has beaten the previous-close baseline.

---

## 2. Features

- **Market Overview:** Active instrument snapshot, directional outlook card, 1-session ATR-14 volatility band, interactive two-scale market chart (`5D`, `1M`, `6M`), top drivers/risks, and tracked instrument directory.
- **Stock Analytics & Interactive Chart:** Clean SVG price + historical AI probability/direction chart with hover tooltips, range filters, and explicit separation of price levels vs probabilities.
- **AI Predictions:** Instrument-specific model routing (`ensemble`, `xgboost`, `lightgbm`), optional collapsible weight/lookback overrides, quantitative feature rationale, evidence breakdown, and explicit numerical-forecast boundary notices.
- **Prediction History:** Paginated SQLite-backed immutable audit trail (`predictions` and `actuals` tables protected by SQLite triggers) with symbol/model filtering.
- **Market Events:** Official RBI monetary/press RSS notices, SEBI regulatory circular feeds, and external macro series (`USD/INR`, Brent crude, S&P 500) aligned cleanly to NSE trading sessions.
- **AI Assistant & System Readiness:** Slide-over conversational assistant powered by local Ollama (`gemma3:12b`, with explicit graceful fallback when offline) plus `/api/health` readiness checks.

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **Backend API** | Python `3.11+` (tested on `3.14`), FastAPI, Uvicorn, Pydantic |
| **Frontend UI** | Vanilla HTML5, CSS3, ES6 JavaScript (zero Node.js / npm build step) |
| **ML & Quantitative Analysis** | XGBoost, LightGBM, Pandas, NumPy, SciPy, Matplotlib |
| **Database** | SQLite (WAL mode, foreign keys, `UPDATE`/`DELETE` immutability triggers) |
| **Market & Event Feeds** | `yfinance`, `httpx`, `beautifulsoup4`, `lxml`, standard-library `urllib` |
| **Local LLM & Optional NLP** | Local Ollama REST API (`gemma3:12b`); optional `ProsusAI/finbert` lazy adapter |
| **Quality & Testing** | Pytest, Ruff |

---

## 4. Architecture Overview

1. **Instrument Registry & Routing (`app/market/instruments.py`, `app/prediction/service.py`):**
   - Strictly isolates equities (`BHARTIARTL`, `TCS`, `RELIANCE`) from benchmark indices (`NIFTY_50`, `NIFTY_TELECOMMUNICATIONS`).
   - Refuses cross-instrument model substitution; missing model weights fail closed as blocked/unavailable (`MODEL_UNAVAILABLE`).
2. **Data Acquisition & Cleaning (`app/market/`):**
   - Fetches historical bars (`YFinanceProvider` / `NiftyIndicesProvider`), normalizes timestamps to `Asia/Kolkata`, validates OHLC geometry, deduplicates, and rejects invalid records without blind interpolation.
3. **Feature Engineering & Zero-Leakage Isolation (`app/training/feature_matrix.py`, `app/prediction/target.py`):**
   - Computes 37 technical/candlestick/trend features for equities & `NIFTY_50` (20 index-compatible features without OHLC/volume fabrication for `NIFTY_TELECOMMUNICATIONS`).
   - Enforces explicit guardrails rejecting any target/future columns from entering model feature matrices.
4. **Ensemble & Contextual LLM (`app/prediction/ensemble.py`, `app/llm/client.py`):**
   - Weighted synthesis of calibrated/documented ML outputs and qualitative LLM context (`gemma3:12b`), falling back transparently to `100%` quantitative ML when Ollama is offline or context is unavailable.
5. **Immutable Persistence (`app/database/`):**
   - Logs predictions prior to realized outcomes with SQLite triggers preventing updates/deletes on `predictions` and `actuals`.

---

## 5. Repository Structure

```text
Share_market_predictor/
├── app/
│   ├── api/                 # FastAPI app factory, Pydantic schemas, routes, static UI
│   │   ├── routes/          # predict, history, events, feedback, chat, health
│   │   └── static/          # index.html, css/styles.css, js/app.js
│   ├── core/                # Settings (.env), logging, canonical schemas
│   ├── database/            # SQLite schema, connection manager, PredictionRepository
│   ├── evaluation/          # Readiness & evaluation helpers
│   ├── events/              # RBI, SEBI, external macro providers & NSE session aligner
│   ├── history/             # Outcome verifier, evaluator, data readiness audit
│   ├── llm/                 # Ollama client, prompt sandboxing, mock client
│   ├── market/              # Instruments, providers, cleaner, indicators, trend, visualizer
│   ├── news/                # Financial RSS news ingestion, cleaner, lazy FinBERT module
│   ├── nlp/                 # NLP exports
│   ├── prediction/          # Target formulation, PredictionService, Ensemble layer
│   └── training/            # Feature matrix, XGBoost/LightGBM, baselines, walk-forward CV
├── data/                    # Runtime SQLite DB & gitkept data folders (DB ignored in Git)
├── docs/                    # Architecture, data sources, decisions, runbook, roadmap
├── models/                  # Trained XGBoost/LightGBM artifacts & JSON metadata (gitignored)
├── research/                # Dataset verification & regression readiness research reports
├── scripts/                 # CLI audits, training, staging, and browser verification tools
├── tests/                   # Automated unit and integration test suite
├── .env.example             # Safe development environment template
├── .env.production.example  # Safe production HTTPS/CORS environment template
├── main.py                  # Environment & setup validation entrypoint
├── requirements.txt         # Runtime & test Python package constraints
└── VERSION                  # Current application version (1.6.0)
```

---

## 6. Installation & Python Environment Setup

### Prerequisites
- Python `3.11+` (verified on Python `3.14`)
- Git
- *(Optional)* Local [Ollama](https://ollama.com/) installation for LLM reasoning and AI Assistant chat

### Setup (Windows PowerShell)

```powershell
git clone https://github.com/naiya555/stock-market-prediction-system.git
cd stock-market-prediction-system

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### Setup (Linux / macOS)

```bash
git clone https://github.com/naiya555/stock-market-prediction-system.git
cd stock-market-prediction-system

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

### Verify Environment

```powershell
python main.py
```

---

## 7. Environment Variable Setup (`.env.example`)

Copy `.env.example` to `.env` before customizing settings locally:

```powershell
Copy-Item .env.example .env
```

`.env` and `.env.*` (except templates) are excluded in `.gitignore`. **Never commit `.env` or any real credentials.**

| Variable | Default / Example | Purpose |
|---|---|---|
| `APP_NAME` | `"Indian Stock Market Prediction System"` | Display title returned by root/health endpoints. |
| `APP_ENV` | `development` | `development`, `testing`, or `production`. Production mode enforces strict startup checks. |
| `APP_DEBUG` | `false` | Enables debug flags when `true`; forbidden (`ValueError`) in `APP_ENV=production`. |
| `APP_LOG_LEVEL` | `INFO` | Python logging verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |
| `APP_TIMEZONE` | `Asia/Kolkata` | Market session timezone for timestamp normalization. |
| `APP_CORS_ORIGINS` | *(local localhost/127.0.0.1 defaults)* | Comma-separated trusted origins. Required and must be non-wildcard `https://` in `production`. |
| `APP_DATA_DIR` | `data/` | Root data storage directory (relative to project root or absolute). |
| `APP_MODEL_DIR` | `models/` | Directory containing trained `.json`/`.txt` models and `*_metadata.json` files. |
| `DATABASE_PATH` | `${APP_DATA_DIR}/predictions.db` | Explicit SQLite database file path (override with an isolated temp DB path during testing). |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Local Ollama server URL (should remain on localhost or private VPC). |
| `OLLAMA_MODEL` | `gemma3:12b` | Local Ollama model tag for contextual reasoning and assistant replies. |
| `OLLAMA_TIMEOUT_SECONDS` | `30.0` | HTTP request timeout for Ollama calls. |
| `OLLAMA_ENABLED` | `true` | Optional toggle (`true`/`false`) supported by `Settings`; set `false` to skip Ollama calls. |

For production deployments behind an HTTPS reverse proxy, use `.env.production.example` as your starting template.

---

## 8. Running FastAPI & Accessing the Web Interface

Start the local server:

```powershell
python -m uvicorn app.api.app:app --host 127.0.0.1 --port 8000
```

Access in your browser:
- **Web Dashboard UI:** `http://127.0.0.1:8000/ui` (or `http://127.0.0.1:8000/`)
- **Health Check:** `http://127.0.0.1:8000/api/health`
- **Swagger API Docs (dev mode only):** `http://127.0.0.1:8000/docs`
- **ReDoc API Docs (dev mode only):** `http://127.0.0.1:8000/redoc`

> Note: When `APP_ENV=production`, `/docs`, `/redoc`, and `/openapi.json` are automatically disabled (`None`). Public exposure must sit behind an HTTPS reverse proxy (Nginx, Caddy, Cloud LB) and must restrict `APP_CORS_ORIGINS` to explicit `https://` origins.

---

## 9. Ollama Setup & Model Requirements

Qualitative explanations (`/api/predict` context enrichment) and `/api/chat` use a local **Ollama** runtime with **`gemma3:12b`**:

```powershell
ollama pull gemma3:12b
ollama serve
```

- Inference falls back cleanly to **quantitative ML-only (`100% ML` weight)** if Ollama is not running or times out, and `/api/health` intentionally checks config readiness without triggering slow LLM generation.

---

## 10. Supported Instruments

| Canonical Symbol | Type | Historical Provider | Active Production Models | Notes |
|---|---|---|---|---|
| `BHARTIARTL` | Equity (`NSE`) | `yfinance` (`BHARTIARTL.NS`) | `xgboost`, `lightgbm`, `ensemble` | 37 canonical technical/candlestick/trend features. |
| `TCS` | Equity (`NSE`) | `yfinance` (`TCS.NS`) | `xgboost`, `lightgbm`, `ensemble` | Dedicated TCS model artifacts (`tcs_*`). |
| `NIFTY_50` | Index (`NSE`) | `yfinance` (`^NSEI`) / NSE Indices | `xgboost`, `lightgbm`, `ensemble` | Dedicated `NIFTY_50` index models (`nifty_50_*`). |
| `NIFTY_TELECOMMUNICATIONS` | Sector Index (`NSE`) | `NiftyIndicesProvider` | `xgboost`, `lightgbm`, `ensemble` | 20 index features (`volume=0`, no synthetic OHLCV); unavailable on Yahoo Finance. |
| `RELIANCE` | Equity (`NSE`) | `yfinance` (`RELIANCE.NS`) | Blocked (`MODEL_UNAVAILABLE`) | Registered in catalog; no persisted model artifacts shipped, intentionally blocked rather than misrouted. |

---

## 11. Data Sources, Terms & Usage Restrictions

| Source | Adapter | Used For | Terms & Restrictions |
|---|---|---|---|
| **Yahoo Finance** (`yfinance`) | `YFinanceProvider`, `ExternalMarketProvider` | Equity OHLCV, `^NSEI`, macro proxies (`INR=X`, `BZ=F`, `^GSPC`) | Unofficial wrapper subject to Yahoo Finance Terms of Service, upstream rate limits, ~15m quote delay, and corporate-action adjustment assumptions. Personal/research use only; **not** for commercial redistribution or live order routing. |
| **NSE Indices Limited** | `NiftyIndicesProvider` | `NIFTY TELECOMMUNICATIONS` / index history | Subject to NSE India terms of use and network availability. Close-only index data preserves zero volume without fabrication. |
| **RBI RSS Feeds** | `RBIEventProvider` | Monetary policy & press releases | Public official RSS (`rbi.org.in`); subject to source uptime and attribution rules. |
| **SEBI RSS Feeds** | `SEBIEventProvider` | Regulatory circulars & orders | Public official RSS (`sebi.gov.in`); date-only items align conservatively to next session. |
| **Google News RSS** | `RSSNewsProvider` | Indian financial headlines | Aggregated public RSS headlines; point-in-time filtered, linguistic context only (not causal trading signals). |

Additional detail is documented in [`docs/data-sources.md`](docs/data-sources.md).

---

## 12. Model Methodology, Validation & Verified Metrics

### Methodology & Anti-Leakage Controls
- **Target:** Next trading-session close-to-close binary return direction (`1 = UP` if $Close_{t+1} > Close_t$, `0 = DOWN` otherwise). Zero-return sessions map deterministically to `DOWN`.
- **Splits & Embargo:** Chronological train/holdout splits and expanding-window walk-forward validation (`app/training/walk_forward.py`) enforce an explicit temporal **outcome embargo (`>= 1` session)** so training label outcomes (`t+1`) never overlap holdout/validation dates.
- **Strict Feature Isolation:** `validate_feature_matrix_isolation` rejects any `target_*`, `next_*`, `future_*`, or `outcome_*` columns. Pre-trained artifacts in `models/` are loaded read-only during API inference (no hidden retraining).

### Verified Holdout Classification Metrics (`models/*_metadata.json`)

> These figures come directly from persisted holdout metadata (`240` evaluation sessions for `BHARTIARTL`, `TCS`, `NIFTY_50`; `241` sessions for `NIFTY_TELECOMMUNICATIONS`). **Direction classifiers do not forecast target prices; RMSE/MAE are not applicable to directional classification.**

| Instrument | Model | Holdout Period | Accuracy | Majority Baseline | Balanced Acc. | Brier Score | Notes |
|---|---|---|---:|---:|---:|---:|---|
| `BHARTIARTL` | XGBoost | `2025-10-29` → `2026-10-19` | `51.25%` | `49.58%` | `51.36%` | `0.2556` | Uncalibrated |
| `BHARTIARTL` | LightGBM | `2025-10-29` → `2026-10-19` | `53.75%` | `49.58%` | `53.86%` | `0.2562` | Uncalibrated |
| `TCS` | XGBoost | `2025-11-03` → `2026-10-23` | `57.50%` | `54.17%` | `58.04%` | `0.2496` | Uncalibrated |
| `TCS` | LightGBM | `2025-11-03` → `2026-10-23` | `57.08%` | `54.17%` | `57.38%` | `0.2488` | Uncalibrated |
| `NIFTY_50` | XGBoost | `2025-11-03` → `2026-10-23` | `52.92%` | `47.50%` | `55.08%` | `0.2504` | High UP recall (`98.25%`), low DOWN recall (`11.90%`) |
| `NIFTY_50` | LightGBM | `2025-11-03` → `2026-10-23` | `51.67%` | `47.50%` | `51.96%` | `0.2505` | Uncalibrated |
| `NIFTY_TELECOMMUNICATIONS` | XGBoost | `2025-11-03` → `2026-10-23` | `58.09%` | `56.85%` | `56.77%` | `0.2469` | Uncalibrated |
| `NIFTY_TELECOMMUNICATIONS` | LightGBM | `2025-11-03` → `2026-10-23` | `56.85%` | `56.85%` | `50.00%` | `0.2472` | Degenerate `ALL_UP` predictions (`recall_down=0%`) |

> **Numerical Regression Research Status (`research/regression_final_review/MASTER_REPORT.md`):** Candidate numerical return/price models did **not** consistently outperform the simple previous-close baseline on MAE/RMSE across walk-forward folds; therefore numerical price prediction remains disabled.

---

## 13. Known Limitations

- **Modest Predictive Skill & Uncalibrated Probabilities:** Holdout accuracies sit roughly `0–5%` above majority-class baselines; predicted probabilities are marked `is_probability_calibrated=False` and should not be treated as true wagering odds.
- **No Numerical Price Forecasts:** Only next-session binary direction and volatility context (ATR-14 bands) are returned.
- **Security Controls for Public Exposure:** No built-in user authentication/RBAC or HTTP rate-limiting middleware is implemented in FastAPI (`SlowAPI`/API gateway must be placed in front if exposed publicly, alongside HTTPS termination and explicit `APP_CORS_ORIGINS`).
- **External Network Dependency & Live Quote Delays:** Market bars rely on external Yahoo Finance / NSE / RSS uptime; live predictions and charts degrade gracefully when offline.
- **Historical Data & Corporate Actions:** NIFTY 50 research audits flagged incomplete independent exchange-level reconciliation and equity corporate-action verification (`PARTIALLY_READY` / `PARTIALLY VERIFIED`).

---

## 14. Testing & Verification

Run automated tests cleanly against isolated/in-memory databases:

```powershell
# Run core unit tests
pytest -v

# Check Python compilation & dependency consistency
python -m compileall -q app tests scripts main.py
python -m pip check
python scripts/run_dependency_audit.py
```

---

## 15. Screenshots & Demo Status

- Static research charts (`bhartiartl_close_price.png`, `bhartiartl_daily_returns.png`) reside under `data/processed/charts/`.
- **Web Dashboard Screenshots:** Current UI screenshots are not committed in the repository. When capturing final release documentation screenshots from `http://127.0.0.1:8000/ui`, capture all six dashboard views:
  1. `Market Overview`
  2. `Stock Analytics` (interactive chart)
  3. `AI Predictions`
  4. `Prediction History`
  5. `Market Events`
  6. `AI Assistant`

---

## 16. License Status

- **No `LICENSE` file currently exists in this repository.** All rights remain reserved by default until an explicit license is chosen and added by the repository owner.
- **Recommendation:** Add an **MIT License** (permissive open-source, compatible with educational/research sharing alongside strong financial disclaimers) if publishing as an open-source project, or retain proprietary licensing if keeping private.

---

## 17. Documentation Index

- [`docs/architecture.md`](docs/architecture.md) — System architecture & component design
- [`docs/data-sources.md`](docs/data-sources.md) — Data sources & temporal isolation rules
- [`docs/deployment-runbook.md`](docs/deployment-runbook.md) — Production environment, backup, & restore runbook
- [`docs/decisions.md`](docs/decisions.md) — Architectural Decision Records
- [`docs/roadmap.md`](docs/roadmap.md) — Milestone roadmap
