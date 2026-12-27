"""REST API Aplikasi Kalibrasi Adaptif PT Royal Eagle Asia (Bab IV.2).
Jalankan: uvicorn api:app --reload      Dokumentasi interaktif: http://localhost:8000/docs
Basis data SQLite (7 tabel relasional, mudah dipindah ke PostgreSQL). Autentikasi JWT & RBAC per peran."""
import calendar, hashlib, hmac, json, os, secrets, sqlite3, subprocess, sys, time
import datetime as dt
from pathlib import Path
from typing import List, Literal, Optional

from config import settings

os.environ.setdefault("OMP_NUM_THREADS", settings.omp_num_threads)
os.environ.setdefault("OPENBLAS_NUM_THREADS", settings.openblas_num_threads)
os.environ.setdefault("MKL_NUM_THREADS", settings.mkl_num_threads)
os.environ.setdefault("LOKY_MAX_CPU_COUNT", settings.loky_max_cpu_count)

import jwt, joblib, pandas as pd
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from features import AMBANG, RAW, alasan, build, diagnosa, peringatan

BASE = Path(__file__).parent
DB = settings.db_path
SECRET = settings.jwt_secret
JWT_EXPIRE_HOURS = settings.jwt_expire_hours
MODEL_DIR = settings.model_dir
PERAN = ("teknisi", "penyelia", "admin")
BATAS = (3, 36)

DATASET_CSV = settings.dataset_csv

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY,
  username TEXT UNIQUE NOT NULL,
  nama TEXT,
  peran TEXT NOT NULL,
  salt TEXT NOT NULL,
  hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pelanggan(
  id INTEGER PRIMARY KEY,
  nama TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS katalog_alat(
  id TEXT PRIMARY KEY,
  nama TEXT NOT NULL,
  jenis TEXT NOT NULL,
  rentang_ukur REAL NOT NULL,
  satuan TEXT DEFAULT '',
  kelas_akurasi_pct REAL NOT NULL,
  mpe REAL NOT NULL,
  tahun_perolehan INTEGER NOT NULL,
  indeks_lingkungan INTEGER NOT NULL,
  jam_pakai_per_bln REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS alat(
  id TEXT PRIMARY KEY,
  katalog_id TEXT NOT NULL REFERENCES katalog_alat(id),
  nama TEXT NOT NULL,
  jenis TEXT NOT NULL,
  pelanggan_id INTEGER NOT NULL REFERENCES pelanggan(id),
  rentang_ukur REAL NOT NULL,
  satuan TEXT,
  kelas_akurasi_pct REAL NOT NULL,
  mpe REAL NOT NULL,
  tahun_perolehan INTEGER NOT NULL,
  indeks_lingkungan INTEGER NOT NULL,
  jam_pakai_per_bln REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS siklus(
  id INTEGER PRIMARY KEY,
  alat_id TEXT NOT NULL REFERENCES alat(id),
  siklus_ke INTEGER NOT NULL,
  tanggal TEXT NOT NULL,
  periode_bln INTEGER NOT NULL,
  jam_pakai_per_bln REAL NOT NULL,
  indeks_lingkungan INTEGER NOT NULL,
  as_found REAL NOT NULL,
  as_left REAL NOT NULL,
  as_left_sebelumnya REAL NOT NULL,
  as_found_sebelumnya REAL,
  dicatat_oleh INTEGER REFERENCES users(id),
  UNIQUE(alat_id, siklus_ke)
);
CREATE TABLE IF NOT EXISTS rekomendasi(
  id INTEGER PRIMARY KEY,
  siklus_id INTEGER UNIQUE NOT NULL REFERENCES siklus(id),
  alat_id TEXT NOT NULL REFERENCES alat(id),
  interval_bln INTEGER NOT NULL,
  jatuh_tempo TEXT NOT NULL,
  model TEXT NOT NULL,
  fitur_json TEXT NOT NULL,
  dibuat TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evaluasi_responden(
  id INTEGER PRIMARY KEY,
  responden TEXT NOT NULL,
  peran_responden TEXT DEFAULT '',
  skor_sus REAL NOT NULL,
  kategori_sus TEXT NOT NULL,
  rata2_uat REAL NOT NULL,
  kewajaran_rekomendasi INTEGER NOT NULL,
  uat_json TEXT NOT NULL,
  sus_json TEXT NOT NULL,
  dibuat TEXT NOT NULL,
  dicatat_oleh INTEGER REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS idx_alat_pelanggan ON alat(pelanggan_id);
CREATE INDEX IF NOT EXISTS idx_alat_katalog ON alat(katalog_id);
CREATE INDEX IF NOT EXISTS idx_siklus_alat_ke ON siklus(alat_id, siklus_ke DESC);
CREATE INDEX IF NOT EXISTS idx_rekomendasi_siklus ON rekomendasi(siklus_id);
CREATE INDEX IF NOT EXISTS idx_rekomendasi_alat ON rekomendasi(alat_id);
"""


# ---------- utilitas ----------
def conn():
    c = sqlite3.connect(DB, timeout=15.0, check_same_thread=False); c.row_factory = sqlite3.Row; c.execute("PRAGMA foreign_keys=ON")
    try: yield c; c.commit()
    finally: c.close()


def hash_pw(pw, salt): return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()


def tambah_user(c, username, pw, nama, peran):
    salt = secrets.token_hex(16)
    c.execute("INSERT OR REPLACE INTO users(username,nama,peran,salt,hash) VALUES(?,?,?,?,?)", (username, nama, peran, salt, hash_pw(pw, salt)))


def seed_katalog(c):
    if c.execute("SELECT 1 FROM katalog_alat").fetchone():
        return
    if not DATASET_CSV.exists():
        return
    df = pd.read_csv(DATASET_CSV)
    grp = df.sort_values("siklus_ke").groupby("id_alat", as_index=False).agg(
        nama=("nama_alat", "first"),
        jenis=("jenis_alat", "first"),
        rentang_ukur=("rentang_ukur", "first"),
        satuan=("satuan", "first"),
        kelas_akurasi_pct=("kelas_akurasi_pct", "first"),
        mpe=("mpe", "first"),
        tahun_perolehan=("tahun_perolehan", "first"),
        indeks_lingkungan=("indeks_lingkungan", "first"),
        jam_pakai_per_bln=("jam_pakai_per_bln", "mean"),
    )
    rows = [
        (
            str(r.id_alat).upper(),
            str(r.nama),
            str(r.jenis),
            float(r.rentang_ukur),
            "" if pd.isna(r.satuan) else str(r.satuan),
            float(r.kelas_akurasi_pct),
            float(r.mpe),
            int(r.tahun_perolehan),
            int(r.indeks_lingkungan),
            round(float(r.jam_pakai_per_bln), 1),
        )
        for r in grp.itertuples(index=False)
    ]
    c.executemany(
        "INSERT OR IGNORE INTO katalog_alat(id,nama,jenis,rentang_ukur,satuan,kelas_akurasi_pct,mpe,tahun_perolehan,indeks_lingkungan,jam_pakai_per_bln) VALUES(?,?,?,?,?,?,?,?,?,?)",
        rows,
    )


def init_db():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(SCHEMA)
    # Migrasi ringan bila basis data lama belum punya kolom katalog_id pada tabel alat
    cols = {r[1] for r in c.execute("PRAGMA table_info(alat)").fetchall()}
    if "katalog_id" not in cols:
        c.execute("ALTER TABLE alat ADD COLUMN katalog_id TEXT")
        c.execute("UPDATE alat SET katalog_id = id WHERE katalog_id IS NULL")
    if not c.execute("SELECT 1 FROM users").fetchone() and settings.seed_users:
        for u, p, n, r in [
            ("teknisi", settings.demo_teknisi_password, "Budi Santoso", "teknisi"),
            ("penyelia", settings.demo_penyelia_password, "Rina Wijaya", "penyelia"),
            ("admin", settings.demo_admin_password, "Dewi Lestari", "admin"),
        ]:
            tambah_user(c, u, p, n, r)
        print("PERINGATAN: akun demo dibuat dari konfigurasi SEED_USERS=1. Ganti kata sandi sebelum dipakai di produksi.")
    seed_katalog(c)
    c.commit(); c.close()


def add_months(d, m):
    y, mo = divmod(d.month - 1 + m, 12); y += d.year; mo += 1
    return dt.date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


def months_between(a, b): return max(1, round((b - a).days / 30.44))


# ---------- model ----------
_M = {"model": None, "meta": None}


def muat_model():
    f = MODEL_DIR / "best_model.joblib"
    if not f.exists(): _M["model"] = _M["meta"] = None; return
    try:
        _M["model"] = joblib.load(f)
        _M["meta"] = json.load(open(MODEL_DIR / "metrics.json", encoding="utf-8"))
    except Exception as exc:
        _M["model"] = _M["meta"] = None
        print(f"PERINGATAN: gagal memuat model ({exc}). Jalankan: python train.py --n-iter 12")


def prediksi_interval(raw: pd.DataFrame):
    if _M["model"] is None: raise HTTPException(503, "Model belum dilatih. Jalankan: python train.py")
    X = build(raw[RAW])
    iv = _M["model"].predict(X).clip(*BATAS).round().astype(int)
    return [int(v) for v in iv], X


# ---------- autentikasi dan hak akses ----------
bearer = HTTPBearer(auto_error=False)
gagal = {}   # pembatasan percobaan login: username -> (jumlah, terkunci_sampai)


def pengguna(cred: HTTPAuthorizationCredentials = Depends(bearer)):
    if not cred: raise HTTPException(401, "Belum masuk")
    try: return jwt.decode(cred.credentials, SECRET, algorithms=["HS256"])
    except jwt.PyJWTError: raise HTTPException(401, "Token tidak valid atau kedaluwarsa")


def butuh(*peran):
    def dep(u=Depends(pengguna)):
        if u["peran"] not in peran: raise HTTPException(403, f"Peran '{u['peran']}' tidak berhak melakukan ini")
        return u
    return dep


# ---------- skema permintaan ----------
class LoginIn(BaseModel): username: str; password: str
class AlatIn(BaseModel):
    id: str = Field(min_length=2, max_length=30); nama: str = Field(min_length=1); jenis: Literal["Tekanan", "Suhu", "Kelistrikan", "Massa"]; pelanggan: str = Field(min_length=1)
    rentang_ukur: float = Field(gt=0); satuan: str = ""; kelas_akurasi_pct: float = Field(gt=0, le=10)
    tahun_perolehan: int = Field(ge=1950, le=2100); indeks_lingkungan: int = Field(ge=1, le=5); jam_pakai_per_bln: float = Field(ge=0, le=744)

    @field_validator("id", "nama", "pelanggan")
    @classmethod
    def tidak_kosong(cls, v: str) -> str:
        s = v.strip()
        if not s: raise ValueError("Isian wajib tidak boleh kosong")
        return s
class KalibrasiIn(BaseModel):
    tanggal: Optional[dt.date] = None; as_found: float = Field(ge=0); as_left: float = Field(ge=0)
    periode_bln: Optional[int] = Field(default=None, ge=1, le=120); jam_pakai_per_bln: Optional[float] = Field(default=None, ge=0, le=744)
    indeks_lingkungan: Optional[int] = Field(default=None, ge=1, le=5); as_left_sebelumnya: Optional[float] = Field(default=None, ge=0)
class PrediksiIn(BaseModel):
    jenis_alat: Literal["Tekanan", "Suhu", "Kelistrikan", "Massa"]; rentang_ukur: float = Field(gt=0); kelas_akurasi_pct: float = Field(gt=0)
    mpe: float = Field(gt=0); usia_alat_thn: float = Field(ge=0); siklus_ke: int = Field(ge=1); periode_bln: int = Field(ge=1)
    jam_pakai_per_bln: float = Field(ge=0); indeks_lingkungan: int = Field(ge=1, le=5); as_left_sebelumnya: float = Field(ge=0)
    as_found_sebelumnya: Optional[float] = Field(default=None, ge=0); as_found: float = Field(ge=0); as_left: float = Field(ge=0)


class EvaluasiIn(BaseModel):
    responden: str = Field(min_length=1, max_length=100)
    peran_responden: str = ""
    uat: List[int] = Field(min_length=4, max_length=4)
    sus: List[int] = Field(min_length=10, max_length=10)

    @field_validator("responden")
    @classmethod
    def resp_ok(cls, v: str) -> str:
        s = v.strip()
        if not s: raise ValueError("Nama responden wajib diisi")
        return s

    @field_validator("uat", "sus")
    @classmethod
    def skala_ok(cls, vals: List[int]) -> List[int]:
        if any(v < 1 or v > 5 for v in vals): raise ValueError("Nilai skala Likert harus antara 1 sampai 5")
        return vals


def kategori_sus(skor: float) -> str:
    return "Sangat baik" if skor > 80 else "Di atas rata-rata" if skor > 68 else "Di bawah rata-rata (≤ 68)"


def kategori_uat(rata2: float) -> str:
    pct = rata2 / 5 * 100
    return "Sangat layak" if pct >= 80 else "Layak" if pct >= 60 else "Cukup" if pct >= 40 else "Kurang layak"


# ---------- aplikasi ----------
app = FastAPI(title="Aplikasi Kalibrasi Adaptif – PT Royal Eagle Asia", version="2.0")
app.add_middleware(GZipMiddleware, minimum_size=500)
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
init_db(); muat_model()


@app.get("/api/health")
def health():
    return {"status": "ok", "model_siap": _M["model"] is not None, "model": _M["meta"]["model_terbaik"] if _M["meta"] else None}


@app.post("/api/login")
def login(b: LoginIn, c=Depends(conn)):
    n, sampai = gagal.get(b.username, (0, 0))
    if sampai > time.time(): raise HTTPException(429, f"Terlalu banyak percobaan. Coba lagi dalam {int(sampai - time.time())} detik")
    r = c.execute("SELECT * FROM users WHERE username=?", (b.username,)).fetchone()
    ok = r is not None and hmac.compare_digest(r["hash"], hash_pw(b.password, r["salt"]))
    if not ok:
        n += 1; gagal[b.username] = (0, time.time() + 60) if n >= 5 else (n, 0)
        raise HTTPException(401, "Nama pengguna atau kata sandi salah")
    gagal.pop(b.username, None)
    tok = jwt.encode({"sub": r["username"], "nama": r["nama"], "peran": r["peran"], "uid": r["id"], "exp": int(time.time()) + JWT_EXPIRE_HOURS * 3600}, SECRET, algorithm="HS256")
    return {"token": tok, "nama": r["nama"], "peran": r["peran"]}


@app.get("/api/me")
def me(u=Depends(pengguna)): return {"username": u["sub"], "nama": u["nama"], "peran": u["peran"]}


@app.get("/api/katalog")
def daftar_katalog(u=Depends(pengguna), c=Depends(conn)):
    q = """SELECT k.*, CASE WHEN a.id IS NOT NULL THEN 1 ELSE 0 END AS terdaftar
           FROM katalog_alat k
           LEFT JOIN alat a ON a.id = k.id
           ORDER BY terdaftar ASC, k.id ASC"""
    return [dict(r) for r in c.execute(q)]


@app.get("/api/pelanggan")
def daftar_pelanggan(u=Depends(pengguna), c=Depends(conn)):
    q = """SELECT p.id, p.nama, COUNT(a.id) AS jumlah_alat
           FROM pelanggan p
           LEFT JOIN alat a ON a.pelanggan_id = p.id
           GROUP BY p.id, p.nama
           ORDER BY p.nama"""
    return [dict(r) for r in c.execute(q)]


@app.get("/api/db/ringkasan")
def ringkasan_db(u=Depends(pengguna), c=Depends(conn)):
    tabel = ["users", "pelanggan", "katalog_alat", "alat", "siklus", "rekomendasi", "evaluasi_responden"]
    hitung = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tabel}
    fk_err = [dict(zip(["table", "rowid", "parent", "fkid"], r)) for r in c.execute("PRAGMA foreign_key_check").fetchall()]
    relasi = [
        {"dari": "katalog_alat", "ke": "alat", "kardinalitas": "1:1 / 1:N", "kunci": "alat.katalog_id → katalog_alat.id"},
        {"dari": "pelanggan", "ke": "alat", "kardinalitas": "1:N", "kunci": "alat.pelanggan_id → pelanggan.id"},
        {"dari": "alat", "ke": "siklus", "kardinalitas": "1:N", "kunci": "siklus.alat_id → alat.id"},
        {"dari": "users", "ke": "siklus", "kardinalitas": "1:N", "kunci": "siklus.dicatat_oleh → users.id"},
        {"dari": "siklus", "ke": "rekomendasi", "kardinalitas": "1:1", "kunci": "rekomendasi.siklus_id → siklus.id & alat_id → alat.id"},
    ]
    return {"jumlah_baris": hitung, "relasi": relasi, "integritas_fk_ok": len(fk_err) == 0, "pelanggaran_fk": fk_err}


@app.post("/api/alat", status_code=201)
def buat_alat(a: AlatIn, u=Depends(butuh("penyelia", "admin")), c=Depends(conn)):
    aid = a.id.upper()
    if c.execute("SELECT 1 FROM alat WHERE id=?", (aid,)).fetchone(): raise HTTPException(409, "ID alat sudah terdaftar")
    c.execute("INSERT OR IGNORE INTO pelanggan(nama) VALUES(?)", (a.pelanggan.strip(),))
    pid = c.execute("SELECT id FROM pelanggan WHERE nama=?", (a.pelanggan.strip(),)).fetchone()[0]
    mpe = a.kelas_akurasi_pct / 100 * a.rentang_ukur
    kat = c.execute("SELECT * FROM katalog_alat WHERE id=?", (aid,)).fetchone()
    if not kat:
        c.execute(
            "INSERT INTO katalog_alat(id,nama,jenis,rentang_ukur,satuan,kelas_akurasi_pct,mpe,tahun_perolehan,indeks_lingkungan,jam_pakai_per_bln) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (aid, a.nama, a.jenis, a.rentang_ukur, a.satuan, a.kelas_akurasi_pct, mpe, a.tahun_perolehan, a.indeks_lingkungan, a.jam_pakai_per_bln),
        )
    else:
        # Pastikan nama alat sinkron dengan master katalog bila ID berasal dari katalog
        a_nama = kat["nama"]
        c.execute(
            "INSERT INTO alat(id,katalog_id,nama,jenis,pelanggan_id,rentang_ukur,satuan,kelas_akurasi_pct,mpe,tahun_perolehan,indeks_lingkungan,jam_pakai_per_bln) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (aid, aid, a_nama, a.jenis, pid, a.rentang_ukur, a.satuan, a.kelas_akurasi_pct, mpe, a.tahun_perolehan, a.indeks_lingkungan, a.jam_pakai_per_bln),
        )
        return {"id": aid, "nama": a_nama, "mpe": mpe, "katalog_id": aid}
    c.execute(
        "INSERT INTO alat(id,katalog_id,nama,jenis,pelanggan_id,rentang_ukur,satuan,kelas_akurasi_pct,mpe,tahun_perolehan,indeks_lingkungan,jam_pakai_per_bln) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (aid, aid, a.nama, a.jenis, pid, a.rentang_ukur, a.satuan, a.kelas_akurasi_pct, mpe, a.tahun_perolehan, a.indeks_lingkungan, a.jam_pakai_per_bln),
    )
    return {"id": aid, "nama": a.nama, "mpe": mpe, "katalog_id": aid}


@app.get("/api/alat")
def daftar_alat(u=Depends(pengguna), c=Depends(conn)):
    q = """WITH stats AS (
             SELECT alat_id, COUNT(*) AS jumlah_siklus, MAX(siklus_ke) AS max_ke
             FROM siklus GROUP BY alat_id
           )
           SELECT a.*, p.nama AS pelanggan,
                  COALESCE(st.jumlah_siklus, 0) AS jumlah_siklus,
                  s.tanggal AS kalibrasi_terakhir,
                  r.interval_bln, r.jatuh_tempo
           FROM alat a
           JOIN pelanggan p ON p.id = a.pelanggan_id
           LEFT JOIN stats st ON st.alat_id = a.id
           LEFT JOIN siklus s ON s.alat_id = a.id AND s.siklus_ke = st.max_ke
           LEFT JOIN rekomendasi r ON r.siklus_id = s.id
           ORDER BY a.id"""
    return [dict(r) for r in c.execute(q)]


@app.post("/api/alat/{alat_id}/kalibrasi", status_code=201)
def catat_kalibrasi(alat_id: str, b: KalibrasiIn, u=Depends(butuh("teknisi", "penyelia")), c=Depends(conn)):
    a = c.execute("SELECT * FROM alat WHERE id=?", (alat_id.upper(),)).fetchone()
    if not a: raise HTTPException(404, "Alat tidak ditemukan")
    if b.as_found > 10 * a["mpe"]:
        raise HTTPException(422, f"as_found melebihi 10x MPE ({a['mpe']:g}); periksa satuan atau nilai")
    tgl = b.tanggal or dt.date.today()
    last = c.execute("SELECT * FROM siklus WHERE alat_id=? ORDER BY siklus_ke DESC LIMIT 1", (a["id"],)).fetchone()
    if last and tgl <= dt.date.fromisoformat(last["tanggal"]): raise HTTPException(422, "Tanggal harus setelah kalibrasi terakhir")
    periode = b.periode_bln or (months_between(dt.date.fromisoformat(last["tanggal"]), tgl) if last else None)
    if not periode: raise HTTPException(422, "periode_bln wajib diisi untuk siklus pertama")
    al_prev = b.as_left_sebelumnya if b.as_left_sebelumnya is not None else (last["as_left"] if last else 0.05 * a["mpe"])
    af_prev = last["as_found"] if last else None
    jam = b.jam_pakai_per_bln if b.jam_pakai_per_bln is not None else a["jam_pakai_per_bln"]
    env = b.indeks_lingkungan or a["indeks_lingkungan"]
    ke = (last["siklus_ke"] + 1) if last else 1
    raw = pd.DataFrame([dict(jenis_alat=a["jenis"], rentang_ukur=a["rentang_ukur"], kelas_akurasi_pct=a["kelas_akurasi_pct"], mpe=a["mpe"],
                             usia_alat_thn=max(0.1, (tgl - dt.date(a["tahun_perolehan"], 1, 1)).days / 365.25), siklus_ke=ke, periode_bln=periode,
                             jam_pakai_per_bln=jam, indeks_lingkungan=env, as_left_sebelumnya=al_prev, as_found_sebelumnya=af_prev,
                             as_found=b.as_found, as_left=b.as_left)])
    (iv,), X = prediksi_interval(raw)
    cur = c.execute("INSERT INTO siklus(alat_id,siklus_ke,tanggal,periode_bln,jam_pakai_per_bln,indeks_lingkungan,as_found,as_left,as_left_sebelumnya,as_found_sebelumnya,dicatat_oleh) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (a["id"], ke, tgl.isoformat(), periode, jam, env, b.as_found, b.as_left, al_prev, af_prev, u["uid"]))
    f = {k: (None if pd.isna(v) else float(v)) for k, v in X.iloc[0].items() if k != "jenis_alat"}
    due = add_months(tgl, iv)
    c.execute("INSERT INTO rekomendasi(siklus_id,alat_id,interval_bln,jatuh_tempo,model,fitur_json,dibuat) VALUES(?,?,?,?,?,?,?)",
              (cur.lastrowid, a["id"], iv, due.isoformat(), _M["meta"]["model_terbaik"], json.dumps(f), dt.datetime.now().isoformat(timespec="seconds")))
    drift_lalu = None
    if last and last["as_left_sebelumnya"] is not None and last["periode_bln"]:
        drift_lalu = (float(last["as_found"]) - float(last["as_left_sebelumnya"])) / (float(last["periode_bln"]) * float(a["mpe"]))
    diag = diagnosa(f, iv, drift_lalu)
    return {"alat_id": a["id"], "siklus_ke": ke, "interval_bln": iv, "jatuh_tempo": due.isoformat(), "model": _M["meta"]["model_terbaik"],
            "alasan": alasan(f, iv), "selisih_vs_12_bln": iv - 12, "diagnosis": diag}


def _jadwal(c):
    q = """WITH latest AS (
             SELECT alat_id, MAX(siklus_ke) AS max_ke FROM siklus GROUP BY alat_id
           )
           SELECT a.id, a.nama, a.jenis, p.nama AS pelanggan, r.interval_bln, r.jatuh_tempo, r.model, r.fitur_json, s.tanggal AS kalibrasi_terakhir, s.siklus_ke
           FROM alat a
           JOIN pelanggan p ON p.id=a.pelanggan_id
           JOIN latest l ON l.alat_id=a.id
           JOIN siklus s ON s.alat_id=l.alat_id AND s.siklus_ke=l.max_ke
           JOIN rekomendasi r ON r.siklus_id=s.id
           ORDER BY r.jatuh_tempo"""
    out = []
    for r in c.execute(q):
        hari = (dt.date.fromisoformat(r["jatuh_tempo"]) - dt.date.today()).days
        f = json.loads(r["fitur_json"])
        st = "Terlambat" if hari < 0 else "Segera" if hari <= 30 else "Perhatian" if hari <= 90 else "Aman"
        out.append(dict(alat_id=r["id"], nama=r["nama"], jenis=r["jenis"], pelanggan=r["pelanggan"], interval_bln=r["interval_bln"], jatuh_tempo=r["jatuh_tempo"],
                        sisa_hari=hari, status=st, peringatan=peringatan(f, r["interval_bln"], hari), alasan=alasan(f, r["interval_bln"]),
                        kalibrasi_terakhir=r["kalibrasi_terakhir"], siklus_ke=r["siklus_ke"], model=r["model"]))
    return out


@app.get("/api/jadwal")
def jadwal(u=Depends(pengguna), c=Depends(conn)): return _jadwal(c)


@app.get("/api/diagnosis")
def diagnosis_semua(u=Depends(pengguna), c=Depends(conn)):
    """Deteksi kondisi alat berbasis 12 ambang aturan (indikasi perhitungan, bukan diagnosis kerusakan fisik)."""
    j = _jadwal(c)
    ringkas = {"Kritis": 0, "Waspada": 0, "Normal": 0, "Stabil": 0}
    items = []
    for x in j:
        aid = x["alat_id"]
        rows = c.execute(
            """SELECT s.siklus_ke, s.tanggal, s.as_found, s.as_left, s.as_left_sebelumnya, s.periode_bln, a.mpe, r.fitur_json, r.interval_bln
               FROM siklus s
               JOIN alat a ON a.id = s.alat_id
               LEFT JOIN rekomendasi r ON r.siklus_id = s.id
               WHERE s.alat_id=? ORDER BY s.siklus_ke ASC""",
            (aid,),
        ).fetchall()
        if not rows:
            continue
        last = rows[-1]
        f = json.loads(last["fitur_json"]) if last["fitur_json"] else {}
        drift_lalu = None
        if len(rows) >= 2:
            prev = rows[-2]
            if prev["periode_bln"] and prev["mpe"]:
                drift_lalu = (float(prev["as_found"]) - float(prev["as_left_sebelumnya"])) / (float(prev["periode_bln"]) * float(prev["mpe"]))
        diag = diagnosa(f, int(last["interval_bln"] or x["interval_bln"]), drift_lalu)
        ringkas[diag["kondisi"]] = ringkas.get(diag["kondisi"], 0) + 1
        riwayat = [
            {
                "siklus_ke": r["siklus_ke"],
                "tanggal": r["tanggal"],
                "as_found_pct": round(float(r["as_found"]) / float(r["mpe"]) * 100, 1) if r["mpe"] else 0,
                "as_left_pct": round(float(r["as_left"]) / float(r["mpe"]) * 100, 1) if r["mpe"] else 0,
            }
            for r in rows
        ]
        items.append({
            "alat_id": aid,
            "nama": x["nama"],
            "jenis": x["jenis"],
            "pelanggan": x["pelanggan"],
            "interval_bln": x["interval_bln"],
            "jatuh_tempo": x["jatuh_tempo"],
            "status_jadwal": x["status"],
            "kondisi": diag["kondisi"],
            "temuan": diag["temuan"],
            "perhitungan": diag["perhitungan"],
            "pembanding_ilac": diag["pembanding_ilac"],
            "riwayat": riwayat,
        })
    urutan = {"Kritis": 0, "Waspada": 1, "Normal": 2, "Stabil": 3}
    items.sort(key=lambda d: (urutan.get(d["kondisi"], 9), d["alat_id"]))
    return {"ringkasan": ringkas, "alat": items, "ambang": AMBANG}


@app.get("/api/laporan")
def laporan(u=Depends(pengguna), c=Depends(conn)):
    j = _jadwal(c); per = {}
    for x in j: per.setdefault(x["pelanggan"], []).append(x)
    ringkas = [dict(pelanggan=k, jumlah_alat=len(v), terlambat=sum(i["status"] == "Terlambat" for i in v), dipercepat=sum(i["interval_bln"] < 12 for i in v),
                    rata2_interval_bln=round(sum(i["interval_bln"] for i in v) / len(v), 1)) for k, v in per.items()]
    bulan = {}
    for x in j: bulan[x["jatuh_tempo"][:7]] = bulan.get(x["jatuh_tempo"][:7], 0) + 1
    return {"per_pelanggan": ringkas, "sebaran_jatuh_tempo_per_bulan": dict(sorted(bulan.items()))}


@app.post("/api/predict")
def predict(b: PrediksiIn, u=Depends(pengguna)):
    """Prediksi tanpa menyimpan. Dipakai untuk simulasi atau layanan model (Bab II.M)."""
    (iv,), X = prediksi_interval(pd.DataFrame([b.model_dump()]))
    f = {k: (None if pd.isna(v) else float(v)) for k, v in X.iloc[0].items() if k != "jenis_alat"}
    return {"interval_bln": iv, "model": _M["meta"]["model_terbaik"], "alasan": alasan(f, iv)}


@app.get("/api/model")
def info_model(u=Depends(pengguna)):
    if not _M["meta"]: raise HTTPException(503, "Model belum dilatih")
    return _M["meta"]


@app.post("/api/model/retrain")
def latih_ulang(n_iter: int = 20, u=Depends(butuh("penyelia"))):
    """Pelatihan ulang (Bab III.C.6). Memakai dataset di data/. Untuk data nyata, ganti berkasnya dengan ekspor tabel siklus."""
    env = {**os.environ, "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS", "4"), "LOKY_MAX_CPU_COUNT": os.environ.get("LOKY_MAX_CPU_COUNT", "4")}
    r = subprocess.run([sys.executable, "train.py", "--n-iter", str(min(max(n_iter, 5), 60))], cwd=BASE, env=env, capture_output=True, text=True, timeout=1800)
    if r.returncode: raise HTTPException(500, r.stderr[-500:])
    muat_model(); return {"status": "selesai", "model_terbaik": _M["meta"]["model_terbaik"], "log": r.stdout[-600:]}


@app.get("/api/evaluasi")
def daftar_evaluasi(u=Depends(butuh("penyelia", "admin")), c=Depends(conn)):
    rows = [dict(r) for r in c.execute("SELECT * FROM evaluasi_responden ORDER BY id DESC")]
    n = len(rows)
    if n:
        avg_sus = round(sum(r["skor_sus"] for r in rows) / n, 2)
        avg_uat = round(sum(r["rata2_uat"] for r in rows) / n, 2)
        avg_kw = round(sum(r["kewajaran_rekomendasi"] for r in rows) / n, 2)
        ringkas = {
            "n_responden": n,
            "target_minimal": 30,
            "terpenuhi": n >= 30,
            "rata2_sus": avg_sus,
            "kategori_sus": kategori_sus(avg_sus),
            "min_sus": min(r["skor_sus"] for r in rows),
            "maks_sus": max(r["skor_sus"] for r in rows),
            "rata2_uat": avg_uat,
            "persen_uat": round(avg_uat / 5 * 100, 1),
            "kategori_uat": kategori_uat(avg_uat),
            "rata2_kewajaran": avg_kw,
        }
    else:
        ringkas = {"n_responden": 0, "target_minimal": 30, "terpenuhi": False}
    return {"ringkasan": ringkas, "responden": rows}


@app.post("/api/evaluasi", status_code=201)
def simpan_evaluasi(b: EvaluasiIn, u=Depends(butuh("penyelia", "admin")), c=Depends(conn)):
    skor = sum((v - 1) if i % 2 == 0 else (5 - v) for i, v in enumerate(b.sus)) * 2.5
    kat = kategori_sus(skor)
    avg_uat = round(sum(b.uat) / 4, 2)
    kw = b.uat[3]
    dibuat = dt.datetime.now().isoformat(timespec="seconds")
    cur = c.execute(
        "INSERT INTO evaluasi_responden(responden,peran_responden,skor_sus,kategori_sus,rata2_uat,kewajaran_rekomendasi,uat_json,sus_json,dibuat,dicatat_oleh) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (b.responden, b.peran_responden.strip(), skor, kat, avg_uat, kw, json.dumps(b.uat), json.dumps(b.sus), dibuat, u["uid"]),
    )
    return {"id": cur.lastrowid, "responden": b.responden, "skor_sus": skor, "kategori_sus": kat, "rata2_uat": avg_uat, "kewajaran_rekomendasi": kw}


@app.delete("/api/evaluasi/{eval_id}")
def hapus_evaluasi(eval_id: int, u=Depends(butuh("penyelia", "admin")), c=Depends(conn)):
    cur = c.execute("DELETE FROM evaluasi_responden WHERE id=?", (eval_id,))
    if cur.rowcount == 0: raise HTTPException(404, "Data responden tidak ditemukan")
    return {"status": "dihapus", "id": eval_id}


app.mount("/", StaticFiles(directory=BASE.parent / "frontend", html=True), name="static")
