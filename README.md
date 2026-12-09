# Indian Stock Market Prediction System

An AI-powered stock market analysis and directional prediction platform built for the Indian stock market using Python, FastAPI, Machine Learning, and local AI integration.

The system uses historical market data and trained machine learning models to generate next-session market direction forecasts for selected Indian stocks and indices. It provides an interactive dashboard for market analysis, AI predictions, prediction history, market events, and AI-assisted insights.

> **Disclaimer:** This project is developed for educational and informational purposes only. It does not provide financial or investment advice or recommendations to buy or sell securities. AI predictions are estimates and may be inaccurate. Past performance does not guarantee future results.

---

## Screenshots

### Dashboard Overview

![Dashboard Overview](ss/s1.jpg)

![Market Dashboard](ss/s2.jpg)

![Stock Analytics](ss/s3.jpg)

### AI Prediction Dashboard

![AI Prediction](ss/ai-prediction.jpg)

### Prediction History

![Prediction History](ss/prediction-history.jpg)

### AI Assistant

![AI Assistant](ss/ai-assistant.jpg)

---

## Overview

The Indian Stock Market Prediction System explores the application of machine learning and artificial intelligence in stock market analysis.

It combines historical market information, data processing, technical features, trained classification models, and optional local AI assistance to provide directional market forecasts.

The platform focuses on predicting whether an instrument may move **UP or DOWN in the next trading session**.

The system also maintains historical prediction records so that previous forecasts and available outcomes can be reviewed.

## Supported Instruments

| Instrument | Category |
|---|---|
| BHARTIARTL | Equity |
| TCS | Equity |
| NIFTY 50 | Index |
| NIFTY Telecommunications | Sectoral Index |

The system maintains instrument-specific model routing and separates equity and index prediction workflows.

## Key Features

### 1. Market Overview
- Interactive market dashboard.
- Instrument selection.
- Historical price visualization.
- AI directional outlook.
- Market information and summary.

### 2. Stock Analytics
- Historical stock analysis.
- Price movement visualization.
- Daily returns analysis.
- Instrument-specific analytical views.

### 3. AI Predictions
- Next-session UP/DOWN directional prediction.
- XGBoost and LightGBM model integration.
- Ensemble prediction routing.
- AI probability visualization.
- Historical prediction tracking.

### 4. Prediction History
- Stores generated prediction records.
- Displays historical predictions.
- Supports instrument-wise prediction tracking.
- Shows available prediction outcomes.

### 5. Market Events
- Market-related news and event information.
- News and macroeconomic feed integration.
- Contextual information for market analysis.

### 6. AI Assistant
- Local AI integration through Ollama.
- Gemma 3 model support.
- Contextual AI assistance.
- Designed to provide explanations using available application information.

### 7. Data Management
- SQLite database integration.
- Historical prediction logging.
- Data-readiness checks.
- Model version tracking.
- Data validation and leakage prevention checks.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| FastAPI | Backend and REST API |
| HTML | Dashboard structure |
| CSS | Dashboard styling |
| JavaScript | Frontend functionality |
| SQLite | Database |
| Pandas | Data processing |
| NumPy | Numerical operations |
| XGBoost | Machine learning classification |
| LightGBM | Machine learning classification |
| Ollama | Local AI model integration |
| Gemma 3 | Local language model |
| Matplotlib | Data visualization |
| Pytest | Automated testing |

---

## System Architecture

```text
                  USER
                    |
                    v
             WEB DASHBOARD
              HTML / CSS
              JavaScript
                    |
                    v
              FASTAPI BACKEND
                    |
          +---------+----------+
          |         |          |
          v         v          v
       MARKET   PREDICTION   AI ASSISTANT
       DATA       SERVICE      OLLAMA
          |         |
          |         v
          |    MODEL ROUTING
          |         |
          |    +----+----+
          |    |         |
          |    v         v
          | XGBOOST   LIGHTGBM
          |    |         |
          |    +----+----+
          |         |
          |         v
          |  DIRECTIONAL
          |   PREDICTION
          |         |
          +---------+
                    |
                    v
               SQLITE DB
```

---

## Machine Learning Approach

The project uses supervised machine learning classification models to estimate the next-session direction of selected instruments.

### Models Used

- XGBoost Classifier
- LightGBM Classifier
- Ensemble prediction routing

### Model Evaluation

The project includes several validation and evaluation practices:

- Time-aware model validation.
- Walk-forward evaluation.
- Feature leakage prevention.
- Embargo between training outcomes and validation periods.
- Comparison against majority-class baselines.
- Instrument-specific model evaluation.

### Recorded Holdout Performance

During the project audit, persisted model metadata reported holdout accuracy values ranging approximately from **51.25% to 58.09%**.

The corresponding majority-class baselines ranged approximately from **47.50% to 56.85%**.

These are historical evaluation results, not live-market performance guarantees. Individual models have limitations. For example, the inspected NIFTY Telecommunications LightGBM model showed an ALL_UP prediction pattern with 0% DOWN recall.

Model accuracy alone should not be treated as evidence of profitability.

---

## Understanding the Predictions

The platform distinguishes between actual market prices, historical AI probabilities, and directional forecasts.

| Dashboard Element | Meaning |
|---|---|
| Solid Blue Line | Actual historical price in ₹ |
| Orange Dotted Line | Historical AI Probability on a separate 0–100% axis |
| Green/Red Markers | Historical AI directional predictions and outcomes |
| Latest AI Direction Forecast | Next-session UP/DOWN estimate |
| Numerical Price Forecast | Unavailable when a validated numerical regression model is not available |

**Important:** AI probability is not a predicted stock price. A directional prediction does not guarantee that the market will move in the predicted direction.

---

## Project Structure

```text
stock-market-prediction-system/
│
├── app/
│   ├── api/
│   │   ├── routes/
│   │   └── static/
│   │       ├── css/
│   │       ├── js/
│   │       └── index.html
│   │
│   ├── core/
│   ├── database/
│   ├── history/
│   ├── market/
│   ├── services/
│   └── training/
│
├── data/
│   └── processed/
│
├── models/
│
├── research/
├── scripts/
├── tests/
│
├── ss/
│   ├── s1.jpg
│   ├── s2.jpg
│   ├── s3.jpg
│   ├── ai-assistant.jpg
│   ├── ai-prediction.jpg
│   └── prediction-history.jpg
│
├── .env.example
├── .env.production.example
├── .gitignore
├── main.py
├── requirements.txt
└── README.md
```

*This is a simplified representation of the project structure. Local databases, trained model artifacts, and other ignored files may not appear in a fresh Git clone.*

---

## Installation and Setup

### Prerequisites

- Python 3.10 or later, compatible with the project dependencies.
- Git.
- Ollama (optional, for local AI assistant functionality).

### 1. Clone the Repository

```bash
git clone https://github.com/naiya555/stock-market-prediction-system.git
```

```bash
cd stock-market-prediction-system
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create your local environment file:

```bash
copy .env.example .env
```

Update the required configuration values in `.env`.

Never upload your actual environment file or credentials to GitHub.

### 5. Restore Model Artifacts

Trained production model artifacts are excluded from the Git repository.

To enable prediction functionality after cloning, restore the required model weights and metadata files into the `models/` directory using the approved model backup or release bundle.

Verify the provided SHA-256 checksums before restoring the artifacts.

Without the required model files, prediction requests may return `MODEL_UNAVAILABLE`.

### 6. Run the Application

Start the FastAPI application using the project's configured Uvicorn entry point.

```bash
uvicorn app.api.app:app --host 127.0.0.1 --port 8000
```

Open the dashboard:

**http://127.0.0.1:8000/ui**

Health endpoint:

**http://127.0.0.1:8000/api/health**

The AI Assistant additionally requires Ollama and the configured local language model to be available.

---

## API

The backend provides REST API functionality through FastAPI.

| Endpoint | Description |
|---|---|
| `GET /api/health` | Application health status |
| `GET /ui` | Web dashboard |

Prediction, analytics, history, and AI assistant functionality are exposed through their respective application routes.

Interactive API documentation is available in development mode through FastAPI's configured documentation routes. These documentation endpoints are disabled in production mode.

---

## Database

The project uses SQLite for local data persistence.

Database functionality includes:

- Prediction history.
- Instrument information.
- Model version information.
- Available prediction outcomes.

The production database is intentionally excluded from the Git repository.

Always maintain separate backups of important database records. Do not upload production or personal database files to GitHub.

---

## Testing

The project uses Pytest for automated testing.

Latest recorded full test-suite result during the final project audit:

```text
993 passed
0 failed
0 skipped
```

Additional reported checks:

- Python compilation check.
- Dependency consistency check.
- Git whitespace validation.
- SQLite database integrity verification.
- Desktop and mobile UI verification.
- Chart rendering and instrument switching.

To run the test suite:

```bash
pytest tests -q
```

Test results may vary depending on the environment and installed dependencies.

---

## Security

The project includes several application-level security measures:

- Environment-based configuration.
- Parameterized SQL queries.
- Input validation using Pydantic.
- Structured API error handling.
- Explicit production CORS configuration.
- Production restrictions on interactive API documentation.
- Database and model artifact exclusion from Git.

For public deployment, additional infrastructure protections such as HTTPS, authentication where appropriate, and rate limiting must be configured.

---

## Known Limitations

- Predictions are estimates and may be inaccurate.
- Market conditions can change unexpectedly.
- Historical model performance does not guarantee future results.
- Model artifacts must be restored separately after cloning.
- Numerical price forecasting remains unavailable without a validated regression model.
- Some models may have limited predictive performance for particular instruments.
- The AI Assistant depends on local Ollama availability and its configured model.
- External data-source availability and usage permissions may vary.

---

## Future Scope

Potential improvements include:

- Expanding coverage to additional Indian stocks and indices.
- Improving model evaluation and monitoring.
- Adding more comprehensive financial news classification.
- Improving historical market-data coverage.
- Advanced model comparison and version tracking.
- Production deployment and monitoring improvements.

---

## Financial Disclaimer

This platform is for educational and informational purposes only. It does not provide investment advice, financial advice, or recommendations to buy or sell securities.

AI-generated predictions are estimates based on available data and may be inaccurate. Past performance does not guarantee future results.

Always conduct your own research and consult a qualified financial professional before making investment decisions.

---

## License

No open-source license is currently included in this repository.

Unless a license is added by the repository owner, all rights are reserved by default. No unrestricted permission to reuse, modify, or redistribute this project should be assumed.

---

## Author

**Naiya Sharma**

GitHub: [@naiya555](https://github.com/naiya555)

Project: [Indian Stock Market Prediction System](https://github.com/naiya555/stock-market-prediction-system)

---

*Developed as an educational machine learning and software engineering project focused on Indian stock market analysis and directional prediction.*
