# Adaptive Calibration Interval System — PT Royal Eagle Asia

A full-stack machine learning web application for determining **adaptive calibration intervals** for helicopter measuring instruments based on metrology drift and usage intensity, powered by **XGBoost Regression**, **FastAPI**, and **SQLite**.

> **Synthetic Data Notice:** All operational calibration records in `dataset/` are **synthetic**, modeled around component metadata, reference numbers, and OEM TBO intervals derived from the Mi-17V-5 (`HA-5159`) component list. The original proprietary component spreadsheet is excluded from this repository.

---

## Table of Contents

- [Key Features](#key-features)
- [Model Performance & Methodology](#model-performance--methodology)
- [Role-Based Access Control (RBAC)](#role-based-access-control-rbac)
- [Database Schema](#database-schema)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Installation & Quick Start](#installation--quick-start)
- [REST API Endpoints](#rest-api-endpoints)
- [License & Notes](#license--notes)

---

## Key Features

- **Adaptive Interval Prediction (`XGBoost Regression`):** Predicts optimal next calibration intervals bounded within **3–36 months**, replacing static 12-month schedules.
- **16-Feature Metrology Pipeline:** Normalizes as-found/as-left deviations against Maximum Permissible Error (MPE) so drift rates remain comparable across different measurement ranges and accuracy classes.
- **12-Rule Condition Diagnostics:** Automatically flags instruments approaching tolerance limits (`70% MPE`), accelerating drift (`1.5x` prior rate), high utilization, harsh environments, or anomalous readings.
- **Explainable Recommendations:** Every predicted interval outputs human-readable reasons and warnings computed directly from feature values in `backend/features.py`.
- **Full Operational Web App (`frontend/index.html`):** Includes 8 interactive views (Dynamic Schedule, Condition Detection, Instrument Master Catalog, Record Calibration, Reports, XGBoost Model Inspector & Retraining, UAT/SUS Evaluation with CSV export, and Methodology), light/dark theme support, plus a standalone offline preview (`demo-statis.html`).
- **JWT Authentication & Role-Based Access Control:** Enforced server-side across all API endpoints.

---

## Model Performance & Methodology

### Ground Truth & Evaluation Strategy
- **Target Variable:** Projected time (months, clipped to `3–36`) until accumulated drift reaches the **70% MPE** safety threshold (aligned with **ILAC-G24 / OIML D 10**), compared against a fixed 12-month baseline.
- **Leakage-Free Split:** **3,268 calibration cycles** across **600 instruments** split **80:20 by instrument ID (`id_alat`)** — **2,628 training rows (480 instruments)** and **640 test rows (120 instruments)** — with **5-Fold Group Cross-Validation** (`fold_cv`) for hyperparameter tuning and early stopping.

### Recorded Benchmark (`backend/models/metrics.json`)

| Model | Test MAE (months) | RMSE | MAPE | R² |
| :--- | :---: | :---: | :---: | :---: |
| **Fixed 12-Month Baseline** | `11.11` | `13.68` | `73.59%` | `-0.417` |
| **XGBoost Regression (Raw)** | `2.45` | `3.42` | `16.38%` | `0.911` |
| **XGBoost Regression (Rounded)** | `2.45` | `3.45` | `16.27%` | `0.910` |

- **5-Fold Group CV MAE:** `2.155 ± 0.092` months
- **Top Features by Importance:** `luar_toleransi` (`58.7%`), `drift_norm_per_bln` (`19.1%`), `jam_pakai_per_bln` (`7.6%`), `rasio_toleransi` (`4.3%`), `intensitas_norm` (`2.4%`)
- **Drift & Usage Feature Share:** `33.9%` combined importance

### Engineered Features (`15 Numeric + 1 Categorical`)
- **Numeric:** `rentang_ukur`, `kelas_akurasi_pct`, `usia_alat_thn`, `siklus_ke`, `periode_bln`, `jam_pakai_per_bln`, `jam_pakai_periode`, `as_left_prev_norm`, `as_found_prev_norm`, `as_left_norm`, `drift_norm_per_bln`, `rasio_toleransi`, `intensitas_norm`, `keparahan_lingkungan`, `luar_toleransi`
- **Categorical:** `jenis_alat` (instrument category, e.g., Electrical, Mass, Pressure, Dimensional)

---

## Role-Based Access Control (RBAC)

Server-side JWT authentication (`HS256`, PBKDF2-HMAC-SHA256 password hashing) guards all protected routes across 3 roles:

| Role | Accessible Modules |
| :--- | :--- |
| **Teknisi** (Technician) | Dynamic Schedule, Condition Detection, Record Calibration, Reports, XGBoost Model, Methodology (6 views) |
| **Penyelia** (Supervisor) | All 8 views, including Instrument Data, Model Retraining, and UAT & SUS Evaluation |
| **Admin** | Dynamic Schedule, Condition Detection, Instrument Data, Reports, XGBoost Model, UAT & SUS Evaluation, Methodology (7 views) |

### Demo Accounts
When `kalibrasi.db` is initialized (and `SEED_USERS=1`), the following demo accounts are seeded:
- `teknisi` / `teknisi123`
- `penyelia` / `penyelia123`
- `admin` / `admin123`

> **Security Warning:** Change `JWT_SECRET` in the environment and disable demo seeding (`SEED_USERS=0`) before any production deployment.

---

## Database Schema

SQLite relational database (`7` tables with foreign-key enforcement enabled via `PRAGMA foreign_keys=ON`):

- `users` — Authenticated accounts and PBKDF2 password hashes
- `pelanggan` — Customer / unit master (`1:N` with `alat`)
- `katalog_alat` — 600-instrument master catalog (`1:N` with `alat`)
- `alat` — Registered operational instruments
- `siklus` — Historical calibration cycles (`UNIQUE(alat_id, siklus_ke)`)
- `rekomendasi` — Predicted intervals, due dates, and JSON feature snapshots (`1:1` with `siklus`)
- `evaluasi_responden` — Persistent UAT & SUS respondent scores with CSV export

---

## Tech Stack

- **Backend:** Python 3.10+, FastAPI (`>=0.110`), Uvicorn (`>=0.27`), Pydantic (`>=2`), PyJWT (`>=2.8`), SQLite
- **Machine Learning:** XGBoost (`>=2.0`), scikit-learn (`>=1.3`), pandas (`>=2.0`), SciPy (`>=1.10`), joblib (`>=1.3`)
- **Frontend:** Single-file responsive web application (`frontend/index.html`) + static preview (`frontend/demo-statis.html`)

---

## Project Structure

```text
kalibrasi-adaptif/
├── backend/
│   ├── api.py                   # FastAPI REST API, JWT auth, RBAC, SQLite schema & endpoints
│   ├── features.py              # 16-feature builder, 12 diagnostic thresholds & explanations
│   ├── train.py                 # XGBoost Group-CV hyperparameter tuning & model evaluation
│   ├── seed_demo.py             # Populates 12 sample instruments via API
│   ├── requirements.txt         # Backend Python dependencies
│   └── models/
│       ├── best_model.joblib    # Pre-trained XGBoost pipeline
│       ├── metrics.json         # Evaluation metrics & feature importances
│       └── perbandingan_model.csv
├── dataset/
│   ├── dataset_kalibrasi_sintetis.csv   # 3,268 cycles / 600 instruments (with split & fold_cv)
│   ├── dataset_kalibrasi_sintetis.xlsx  # Multi-sheet workbook (Data, Dictionary, Validation)
│   └── generate_dataset.py              # Synthetic metrology degradation generator
├── frontend/
│   ├── index.html               # Main interactive web interface
│   ├── demo-statis.html         # Offline static preview (no backend required)
│   └── logo.svg                 # Application metrology icon
├── jalankan.bat                 # 1-click Windows launcher
├── jalankan.sh                  # 1-click macOS / Linux launcher
└── README.md                    # Project documentation
```

---

## Installation & Quick Start

### Option 1: 1-Click Launcher (Recommended)

- **Windows:** Double-click **`jalankan.bat`**
- **macOS / Linux:**
  ```bash
  # macOS only (first time, required by XGBoost OpenMP): brew install libomp
  chmod +x jalankan.sh
  ./jalankan.sh
  ```

The launcher automatically creates `.venv`, installs dependencies, verifies `best_model.joblib` (retraining if incompatible with your local Python version), seeds 12 demo instruments into `kalibrasi.db`, and starts the server at `http://127.0.0.1:8000`.

### Option 2: Manual Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/dimsmadani/kalibrasi-adaptif-eagle-asia.git
   cd kalibrasi-adaptif-eagle-asia/backend
   ```

2. **Create a virtual environment and install dependencies:**
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **(Optional) Retrain the XGBoost model & seed demo data:**
   ```bash
   python train.py --n-iter 30
   python seed_demo.py
   ```

4. **Run the API and web UI:**
   ```bash
   uvicorn api:app --host 127.0.0.1 --port 8000 --reload
   ```

Open **`http://127.0.0.1:8000`** for the web app or **`http://127.0.0.1:8000/docs`** for interactive Swagger API docs.

---

## REST API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health check |
| `POST` | `/api/login` | Authenticate user and return JWT bearer token |
| `GET` | `/api/me` | Current authenticated user profile |
| `GET` | `/api/katalog` | List master catalog (`600` instruments) |
| `GET` | `/api/pelanggan` | List registered customer units |
| `GET` | `/api/db/ringkasan` | Database row counts and integrity summary |
| `GET` / `POST` | `/api/alat` | List or register operational instruments |
| `POST` | `/api/alat/{alat_id}/kalibrasi` | Record calibration cycle and compute adaptive interval |
| `GET` | `/api/jadwal` | Dynamic calibration due schedule |
| `GET` | `/api/diagnosis` | 12-rule condition diagnostics across instruments |
| `GET` | `/api/laporan` | Calibration history & compliance summary report |
| `POST` | `/api/predict` | Direct ML interval prediction from raw cycle inputs |
| `GET` | `/api/model` | Model metadata, CV metrics, and feature importances |
| `POST` | `/api/model/retrain` | Retrain XGBoost model (`penyelia` role only) |
| `GET` / `POST` / `DELETE` | `/api/evaluasi` | Manage UAT & SUS respondent evaluations |

---

## License & Notes

- Developed as an undergraduate Informatics thesis implementation for adaptive metrology interval scheduling (case study: PT Royal Eagle Asia).
- To regenerate the synthetic dataset from an external component spreadsheet:
  ```bash
  python dataset/generate_dataset.py <component_list.xls> dataset
  ```
