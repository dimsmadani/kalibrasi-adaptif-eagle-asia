"""Integration tests for FastAPI REST endpoints, JWT auth, RBAC, ML prediction, and static frontend."""

from __future__ import annotations

import datetime as dt


def test_health_endpoint_returns_ok(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "model_siap" in body


def test_frontend_static_assets_are_served(client):
    for path in ("/", "/css/tokens.css", "/css/components.css", "/js/app.js", "/js/api.js", "/logo.svg"):
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"


def test_login_success_and_me_profile(client):
    login = client.post("/api/login", json={"username": "penyelia", "password": "penyelia123"})
    assert login.status_code == 200
    data = login.json()
    assert data["peran"] == "penyelia"
    assert data["token"]

    me = client.get("/api/me", headers={"Authorization": f"Bearer {data['token']}"})
    assert me.status_code == 200
    assert me.json()["username"] == "penyelia"


def test_login_invalid_password_rejected_and_protected_route_requires_token(client):
    assert client.get("/api/me").status_code == 401
    bad = client.post("/api/login", json={"username": "penyelia", "password": "wrong-password"})
    assert bad.status_code == 401


def test_rbac_enforcement_across_roles(client, teknisi_headers, admin_headers, penyelia_headers):
    sample_alat = {
        "id": "TST-001",
        "nama": "Pressure Gauge Test",
        "jenis": "Tekanan",
        "pelanggan": "Unit Avionik",
        "rentang_ukur": 100.0,
        "satuan": "bar",
        "kelas_akurasi_pct": 1.0,
        "tahun_perolehan": 2022,
        "indeks_lingkungan": 3,
        "jam_pakai_per_bln": 180.0,
    }
    # Teknisi cannot register instruments or view UAT/SUS evaluation
    assert client.post("/api/alat", json=sample_alat, headers=teknisi_headers).status_code == 403
    assert client.get("/api/evaluasi", headers=teknisi_headers).status_code == 403

    # Admin can register instruments and view evaluation, but cannot record calibration
    created = client.post("/api/alat", json=sample_alat, headers=admin_headers)
    assert created.status_code == 201
    assert created.json()["mpe"] == 1.0

    # Duplicate ID rejected with 409
    dup = client.post("/api/alat", json=sample_alat, headers=penyelia_headers)
    assert dup.status_code == 409

    # Admin cannot record calibration cycles
    kal_payload = {
        "tanggal": dt.date.today().isoformat(),
        "as_found": 0.4,
        "as_left": 0.05,
        "periode_bln": 12,
    }
    assert client.post("/api/alat/TST-001/kalibrasi", json=kal_payload, headers=admin_headers).status_code == 403


def test_calibration_recording_prediction_schedule_and_diagnosis(client, penyelia_headers, teknisi_headers):
    alat_payload = {
        "id": "TST-CAL-01",
        "nama": "Digital Multimeter Test",
        "jenis": "Kelistrikan",
        "pelanggan": "Hanggar Mi-17",
        "rentang_ukur": 500.0,
        "satuan": "V",
        "kelas_akurasi_pct": 0.5,
        "tahun_perolehan": 2021,
        "indeks_lingkungan": 4,
        "jam_pakai_per_bln": 260.0,
    }
    assert client.post("/api/alat", json=alat_payload, headers=penyelia_headers).status_code == 201

    # > 10x MPE must be rejected (MPE = 2.5, so 30.0 > 25.0)
    bad_kal = {
        "tanggal": "2026-06-01",
        "as_found": 30.0,
        "as_left": 0.1,
        "periode_bln": 12,
    }
    assert client.post("/api/alat/TST-CAL-01/kalibrasi", json=bad_kal, headers=teknisi_headers).status_code == 422

    # Valid calibration cycle produces XGBoost interval recommendation (3..36 months)
    ok_kal = {
        "tanggal": "2026-06-01",
        "as_found": 1.8,
        "as_left": 0.1,
        "periode_bln": 12,
    }
    resp = client.post("/api/alat/TST-CAL-01/kalibrasi", json=ok_kal, headers=teknisi_headers)
    assert resp.status_code == 201
    result = resp.json()
    assert 3 <= result["interval_bln"] <= 36
    assert result["siklus_ke"] == 1
    assert result["diagnosis"]["kondisi"] in {"Kritis", "Waspada", "Normal", "Stabil"}

    # Schedule, diagnosis, report, and DB integrity reflect the recorded cycle
    jadwal = client.get("/api/jadwal", headers=teknisi_headers)
    assert jadwal.status_code == 200
    assert any(item["alat_id"] == "TST-CAL-01" for item in jadwal.json())

    diag = client.get("/api/diagnosis", headers=teknisi_headers)
    assert diag.status_code == 200
    assert len(diag.json()["alat"]) >= 1

    lap = client.get("/api/laporan", headers=teknisi_headers)
    assert lap.status_code == 200
    assert len(lap.json()["per_pelanggan"]) >= 1

    db_sum = client.get("/api/db/ringkasan", headers=penyelia_headers)
    assert db_sum.status_code == 200
    assert db_sum.json()["integritas_fk_ok"] is True


def test_stateless_predict_endpoint(client, teknisi_headers):
    payload = {
        "jenis_alat": "Tekanan",
        "rentang_ukur": 100.0,
        "kelas_akurasi_pct": 1.0,
        "mpe": 1.0,
        "usia_alat_thn": 3.5,
        "siklus_ke": 2,
        "periode_bln": 12,
        "jam_pakai_per_bln": 240.0,
        "indeks_lingkungan": 3,
        "as_left_sebelumnya": 0.05,
        "as_found_sebelumnya": 0.30,
        "as_found": 0.65,
        "as_left": 0.08,
    }
    resp = client.post("/api/predict", json=payload, headers=teknisi_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert 3 <= body["interval_bln"] <= 36
    assert len(body["alasan"]) >= 2


def test_evaluasi_uat_sus_crud(client, penyelia_headers):
    payload = {
        "responden": "Responden Uji 01",
        "peran_responden": "Teknisi Kalibrasi",
        "uat": [5, 4, 5, 4],
        "sus": [5, 1, 5, 1, 5, 1, 5, 1, 5, 1],
    }
    created = client.post("/api/evaluasi", json=payload, headers=penyelia_headers)
    assert created.status_code == 201
    data = created.json()
    assert data["skor_sus"] == 100.0
    assert data["rata2_uat"] == 4.5

    listed = client.get("/api/evaluasi", headers=penyelia_headers)
    assert listed.status_code == 200
    assert listed.json()["ringkasan"]["n_responden"] == 1

    deleted = client.delete(f"/api/evaluasi/{data['id']}", headers=penyelia_headers)
    assert deleted.status_code == 200
    assert deleted.json()["status"] == "dihapus"
