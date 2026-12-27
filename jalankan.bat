@echo off
setlocal
title Aplikasi Kalibrasi Adaptif - PT Royal Eagle Asia
cd /d "%~dp0backend"

set OMP_NUM_THREADS=2
set OPENBLAS_NUM_THREADS=2
set MKL_NUM_THREADS=2
set LOKY_MAX_CPU_COUNT=2

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Membuat virtual environment Python...
    python -m venv .venv
)

".venv\Scripts\python.exe" -c "import fastapi, uvicorn, xgboost, joblib, jwt, pandas, sklearn" >nul 2>&1
if errorlevel 1 (
    echo [2/4] Menginstal dependensi backend...
    ".venv\Scripts\pip.exe" install -q -r requirements.txt
) else (
    echo [2/4] Dependensi siap.
)

".venv\Scripts\python.exe" -c "import joblib; joblib.load('models/best_model.joblib')" >nul 2>&1
if errorlevel 1 (
    echo [3/4] Melatih model ML agar sesuai versi Python lokal...
    ".venv\Scripts\python.exe" train.py --n-iter 12
) else (
    echo [3/4] Model ML siap.
)

if not exist "kalibrasi.db" (
    echo [4/4] Mengisi data demo 12 alat...
    ".venv\Scripts\python.exe" seed_demo.py
) else (
    echo [4/4] Basis data siap.
)

echo.
echo ========================================================
echo  Server berjalan di : http://127.0.0.1:8000
echo  Dokumentasi API    : http://127.0.0.1:8000/docs
echo  Akun demo          : penyelia / penyelia123
echo  Tekan Ctrl+C untuk menghentikan server.
echo ========================================================
echo.

start "" /b cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8000"
".venv\Scripts\uvicorn.exe" api:app --host 127.0.0.1 --port 8000
pause
