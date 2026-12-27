"""Konfigurasi terpusat berbasis environment variables (.env) untuk Aplikasi Kalibrasi Adaptif."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - fallback bila python-dotenv belum terpasang
    load_dotenv = None

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent


def load_environment() -> None:
    """Memuat file .env dari root repositori dan folder backend tanpa menimpa env OS."""
    if load_dotenv is None:
        return
    for env_file in (ROOT_DIR / ".env", BACKEND_DIR / ".env"):
        if env_file.exists():
            load_dotenv(env_file, override=False)


def _resolve_path(raw: str | None, default: Path) -> Path:
    if not raw:
        return default
    p = Path(raw)
    return p if p.is_absolute() else (ROOT_DIR / p).resolve()


@dataclass(frozen=True)
class Settings:
    app_env: str
    host: str
    port: int
    cors_origins: tuple[str, ...]
    jwt_secret: str
    jwt_expire_hours: int
    db_path: str
    model_dir: Path
    dataset_csv: Path
    seed_users: bool
    demo_teknisi_password: str
    demo_penyelia_password: str
    demo_admin_password: str
    omp_num_threads: str
    openblas_num_threads: str
    mkl_num_threads: str
    loky_max_cpu_count: str


def get_settings() -> Settings:
    """Membaca konfigurasi terbaru dari environment variables (mendukung override saat testing)."""
    load_environment()
    raw_origins = os.environ.get("CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000")
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
    return Settings(
        app_env=os.environ.get("APP_ENV", "development"),
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        cors_origins=origins,
        jwt_secret=os.environ.get("JWT_SECRET", "GANTI-DI-PRODUKSI-" + "x" * 32),
        jwt_expire_hours=int(os.environ.get("JWT_EXPIRE_HOURS", "8")),
        db_path=str(_resolve_path(os.environ.get("DB_PATH"), BACKEND_DIR / "kalibrasi.db")),
        model_dir=_resolve_path(os.environ.get("MODEL_DIR"), BACKEND_DIR / "models"),
        dataset_csv=_resolve_path(
            os.environ.get("DATASET_CSV"),
            ROOT_DIR / "dataset" / "dataset_kalibrasi_sintetis.csv",
        ),
        seed_users=os.environ.get("SEED_USERS", "1").strip().lower() in {"1", "true", "yes"},
        demo_teknisi_password=os.environ.get("DEMO_TEKNISI_PASSWORD", "teknisi123"),
        demo_penyelia_password=os.environ.get("DEMO_PENYELIA_PASSWORD", "penyelia123"),
        demo_admin_password=os.environ.get("DEMO_ADMIN_PASSWORD", "admin123"),
        omp_num_threads=os.environ.get("OMP_NUM_THREADS", "2"),
        openblas_num_threads=os.environ.get("OPENBLAS_NUM_THREADS", "2"),
        mkl_num_threads=os.environ.get("MKL_NUM_THREADS", "2"),
        loky_max_cpu_count=os.environ.get("LOKY_MAX_CPU_COUNT", "2"),
    )


settings = get_settings()
