# Aplikasi Kalibrasi Adaptif — PT Royal Eagle Asia

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)
![XGBoost](https://img.shields.io/badge/XGBoost-Regression-EB5E28)
![Tests](https://img.shields.io/badge/Tests-pytest-0A9EDC?logo=pytest&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)

Web-based **Adaptive Calibration Interval Recommendation System** powered by **XGBoost Regression**, **FastAPI**, **JWT + RBAC**, and a **7-table SQLite relational schema**. Built for helicopter metrology instrument maintenance (Mi-17V-5 HA-5159 component baseline, **PT Royal Eagle Asia**) following **ILAC-G24 / OIML D 10 (70% MPE safety threshold)**.

---

## Table of Contents

- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Model Benchmark](#model-benchmark)
- [Project Structure](#project-structure)
- [Environment Configuration (.env)](#environment-configuration-env)
- [Quick Start (Local & Docker)](#quick-start-local--docker)
- [API Endpoints & RBAC Matrix](#api-endpoints--rbac-matrix)
- [Running Tests (pytest)](#running-tests-pytest)
- [Author](#author)

---

## Key Features

- **Adaptive Interval Prediction (XGBoost Regression):** Engineered **16 features** (15 normalized metrology/drift/usage features + 1 categorical instrument type) to predict safe calibration intervals (`3–36 months`) before cumulative drift reaches **70% MPE**.
- **12-Parameter Condition Detection:** Automatically classifies instruments (`Kritis`, `Waspada`, `Normal`, `Stabil`), compares against conventional ILAC-G24 staircase decisions, and renders per-cycle SVG control charts.
- **Role-Based Access Control (JWT + RBAC):** Secure PBKDF2-HMAC-SHA256 password hashing, login brute-force throttling, and strict role guards across `teknisi`, `penyelia`, and `admin`.
- **Relational SQLite Database (0 FK Violations):** 7 normalized tables (`users`, `pelanggan`, `katalog_alat`, `alat`, `siklus`, `rekomendasi`, `evaluasi_responden`) with `PRAGMA foreign_keys=ON` and live integrity verification.
- **Persistent UAT & SUS Evaluation Module:** Records respondent questionnaires (`>= 30` target progress), computes SUS & UAT scores automatically, and exports CSV reports.
- **Modular Vanilla ES-Module Frontend:** Clean separation of design tokens, component CSS, API/state layer, SVG charts, and per-tab views with Light/Dark theme support.

---

## System Architecture

```text
Frontend (Modular HTML + CSS Tokens + ES Modules)
   │  REST (JSON + Bearer JWT)
   ▼
FastAPI Backend (backend/api.py + backend/config.py [.env])
   ├──► Auth & RBAC Layer (PBKDF2 + HS256 JWT + Rate Limiter)
   ├──► Feature & Rule Engine (backend/features.py — 16 features, 12 thresholds)
   ├──► XGBoost Regressor Pipeline (backend/models/best_model.joblib)
   └──► SQLite Relational DB (7 tables, WAL mode, FK integrity)
```

---

## Model Benchmark

Evaluated on an **80:20 instrument-grouped split** (`480` training instruments / `2,628` cycles vs. `120` unseen test instruments / `640` cycles) with **5-Fold Group Cross-Validation** and early stopping (`backend/models/metrics.json`):

| Approach | 5-Fold CV MAE | Test MAE (months) | Test RMSE (months) | Test MAPE (%) | Test $R^2$ |
|---|---:|---:|---:|---:|---:|
| **XGBoost Regression (Active)** | **2.15 ± 0.09** | **2.45** | **3.42** | **16.38%** | **0.911** |
| Fixed 12-Month Baseline | — | 11.11 | 13.68 | 73.59% | -0.417 |

---

## Project Structure

```text
sistem-kalibrasi-adaptif/
├── backend/
│   ├── api.py                   # FastAPI REST API, JWT/RBAC, SQLite CRUD & static mount
│   ├── config.py                # Centralized .env configuration loader
│   ├── features.py              # 16 engineered features, explainability & 12-rule diagnosis
│   ├── train.py                 # 5-Fold Group CV + early-stopping XGBoost training script
│   ├── seed_demo.py             # Operational demo data seeder
│   ├── models/                  # best_model.joblib, metrics.json, perbandingan_model.csv
│   ├── requirements.txt         # Production Python dependencies
│   └── requirements-dev.txt     # Test & dev dependencies (pytest, pytest-cov)
├── frontend/
│   ├── index.html               # Semantic application shell (zero inline CSS/JS)
│   ├── demo-statis.html         # Standalone static preview
│   ├── logo.svg                 # Application metrology icon
│   ├── css/
│   │   ├── tokens.css           # Light/Dark theme CSS variables & base styles
│   │   └── components.css       # Layout, KPIs, tables, forms, badges & responsive rules
│   └── js/
│       ├── app.js               # Router, RBAC navigation & app bootstrap
│       ├── api.js               # Fetch wrapper, JWT headers & shared formatters
│       ├── state.js             # Centralized UI state store
│       ├── components/          # theme.js, auth.js, charts.js
│       └── views/               # jadwal.js, diagnosis.js, catat.js, alat.js, laporan.js, model.js, evaluasi.js
├── dataset/
│   ├── dataset_kalibrasi_sintetis.csv
│   ├── dataset_kalibrasi_sintetis.xlsx
│   └── generate_dataset.py
├── tests/
│   ├── conftest.py              # Isolated temp SQLite & role-authenticated TestClient fixtures
│   ├── test_features.py         # Unit tests for feature engineering & 12-rule diagnosis
│   └── test_api.py              # API, auth, RBAC, prediction & static serving integration tests
├── .env.example                 # Environment variable template (copy to .env)
├── Dockerfile                   # Production Python 3.11-slim container with healthcheck
├── docker-compose.yml           # Container orchestration with persistent SQLite volume
├── .dockerignore
├── pytest.ini
├── jalankan.bat / jalankan.sh   # 1-click Windows & macOS/Linux launchers
└── README.md
```

---

## Environment Configuration (`.env`)

Copy `.env.example` to `.env` before running in production and replace `JWT_SECRET` with a strong random secret:

```bash
cp .env.example .env
```

| Variable | Default | Description |
|---|---|---|
| `APP_ENV` | `development` | Runtime environment (`development` / `production`) |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Uvicorn bind address and port |
| `CORS_ORIGINS` | `http://127.0.0.1:8000,...` | Comma-separated allowed CORS origins |
| `JWT_SECRET` | *(dev fallback)* | Secret key for signing HS256 JWT tokens (**must change in production**) |
| `JWT_EXPIRE_HOURS` | `8` | JWT token validity duration in hours |
| `DB_PATH` | `backend/kalibrasi.db` | Path to SQLite database file |
| `MODEL_DIR` | `backend/models` | Directory containing `best_model.joblib` & `metrics.json` |
| `DATASET_CSV` | `dataset/dataset_kalibrasi_sintetis.csv` | Master dataset used to seed `katalog_alat` |
| `SEED_USERS` | `1` | Set to `0` in production to disable demo account seeding |
| `DEMO_*_PASSWORD` | `teknisi123` / `penyelia123` / `admin123` | Passwords for seeded demo accounts |

---

## Quick Start (Local & Docker)

### Option 1: Docker Compose (Recommended)

```bash
cp .env.example .env
docker compose up --build -d
```

Open `http://127.0.0.1:8000` (Swagger docs at `http://127.0.0.1:8000/docs`).

### Option 2: Manual Local Setup

```bash
python -m venv backend/.venv
# Windows: backend\.venv\Scripts\activate
# macOS/Linux: source backend/.venv/bin/activate
pip install -r backend/requirements.txt

cp .env.example .env
cd backend
uvicorn api:app --host 127.0.0.1 --port 8000 --reload
```

### Option 3: 1-Click Script
- **Windows:** double-click `jalankan.bat`
- **macOS/Linux:** `chmod +x jalankan.sh && ./jalankan.sh`

---

## API Endpoints & RBAC Matrix

| Role | Accessible Modules & Capabilities |
|---|---|
| **`teknisi`** | Dynamic Schedule, Condition Detection, Record Calibration, Reports, Model Info, Methods |
| **`admin`** | Dynamic Schedule, Condition Detection, Instrument Master CRUD, Reports, Model Info, UAT & SUS Evaluation, Methods |
| **`penyelia`** | Full access (all 8 modules including Instrument CRUD, Calibration Recording, XGBoost Retraining, and UAT & SUS) |

Key REST endpoints: `GET /api/health`, `POST /api/login`, `GET /api/me`, `GET /api/katalog`, `GET/POST /api/alat`, `POST /api/alat/{id}/kalibrasi`, `POST /api/predict`, `GET /api/jadwal`, `GET /api/diagnosis`, `GET /api/laporan`, `GET /api/model`, `POST /api/model/retrain`, `GET/POST/DELETE /api/evaluasi`, `GET /api/db/ringkasan`.

---

## Running Tests (`pytest`)

Install development dependencies and run the full unit + integration test suite (uses an isolated temporary SQLite database automatically):

```bash
pip install -r backend/requirements-dev.txt
pytest
```

---

## Author

**Achmad Dimas Madani** — S1 Sistem Informasi, UIN Syarif Hidayatullah Jakarta  
Portfolio: [portofolio-madani.vercel.app](https://portofolio-madani.vercel.app) · GitHub: [@dimsmadani](https://github.com/dimsmadani)
