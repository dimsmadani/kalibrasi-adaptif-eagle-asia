#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/backend"

export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=2
export MKL_NUM_THREADS=2
export LOKY_MAX_CPU_COUNT=2

if [ ! -x ".venv/bin/python" ]; then
  echo "[1/4] Membuat virtual environment Python..."
  python3 -m venv .venv
fi

. .venv/bin/activate

if ! python -c "import fastapi, uvicorn, xgboost, joblib, jwt, pandas, sklearn" >/dev/null 2>&1; then
  echo "[2/4] Menginstal dependensi backend..."
  pip install -q -r requirements.txt
else
  echo "[2/4] Dependensi siap."
fi

if ! python -c "import joblib; joblib.load('models/best_model.joblib')" >/dev/null 2>&1; then
  echo "[3/4] Melatih model ML agar sesuai lingkungan lokal..."
  python train.py --n-iter 12
else
  echo "[3/4] Model ML siap."
fi

if [ ! -f "kalibrasi.db" ]; then
  echo "[4/4] Mengisi data demo 12 alat..."
  python seed_demo.py
else
  echo "[4/4] Basis data siap."
fi

echo ""
echo "========================================================"
echo " Server berjalan di : http://127.0.0.1:8000"
echo " Dokumentasi API    : http://127.0.0.1:8000/docs"
echo " Akun demo          : penyelia / penyelia123"
echo " Tekan Ctrl+C untuk menghentikan server."
echo "========================================================"
echo ""

if command -v open >/dev/null 2>&1; then
  (sleep 2 && open http://127.0.0.1:8000) &
fi
uvicorn api:app --host 127.0.0.1 --port 8000
