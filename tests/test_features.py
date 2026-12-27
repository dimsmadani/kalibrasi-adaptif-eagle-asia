"""Unit tests for metrology feature engineering, explanations, and 12-rule condition detection."""

from __future__ import annotations

import pandas as pd
import pytest

from features import AMBANG, FEATURES, RAW, alasan, build, diagnosa, peringatan


def _sample_raw(**overrides) -> pd.DataFrame:
    row = {
        "jenis_alat": "Tekanan",
        "rentang_ukur": 100.0,
        "kelas_akurasi_pct": 1.0,
        "mpe": 1.0,
        "usia_alat_thn": 4.0,
        "siklus_ke": 3,
        "periode_bln": 12,
        "jam_pakai_per_bln": 160.0,
        "indeks_lingkungan": 2,
        "as_left_sebelumnya": 0.05,
        "as_found_sebelumnya": 0.20,
        "as_found": 0.25,
        "as_left": 0.05,
    }
    row.update(overrides)
    return pd.DataFrame([row])


def test_build_returns_all_16_features_normalized():
    df = _sample_raw(jam_pakai_per_bln=200.0, indeks_lingkungan=4, as_found=0.5, as_left=0.1, as_left_sebelumnya=0.1)
    X = build(df[RAW])

    assert list(X.columns) == FEATURES
    assert len(X.columns) == 16
    row = X.iloc[0]
    assert row["jam_pakai_periode"] == pytest.approx(2400.0)
    assert row["rasio_toleransi"] == pytest.approx(0.5)
    assert row["as_left_norm"] == pytest.approx(0.1)
    assert row["drift_norm_per_bln"] == pytest.approx((0.5 - 0.1) / 12.0)
    assert row["intensitas_norm"] == pytest.approx(0.5)
    assert row["keparahan_lingkungan"] == pytest.approx(0.8)
    assert row["luar_toleransi"] == pytest.approx(0.0)


def test_build_caps_intensitas_and_flags_out_of_tolerance():
    df = _sample_raw(jam_pakai_per_bln=600.0, as_found=1.4, mpe=1.0)
    row = build(df[RAW]).iloc[0]

    assert row["intensitas_norm"] == pytest.approx(1.0)
    assert row["luar_toleransi"] == pytest.approx(1.0)
    assert row["rasio_toleransi"] == pytest.approx(1.4)


def test_diagnosa_classifies_kritis_when_out_of_tolerance():
    X = build(_sample_raw(as_found=1.25, as_left=0.08, periode_bln=6)[RAW]).iloc[0].to_dict()
    result = diagnosa(X, iv=4)

    assert result["kondisi"] == "Kritis"
    titles = {item["judul"] for item in result["temuan"]}
    assert "Di luar toleransi" in titles
    assert result["pembanding_ilac"]["searah"] is True


def test_diagnosa_detects_acceleration_and_poor_adjustment():
    X = build(_sample_raw(as_found=0.75, as_left=0.30, as_left_sebelumnya=0.05, periode_bln=12)[RAW]).iloc[0].to_dict()
    result = diagnosa(X, iv=8, drift_lalu=0.01)

    assert result["kondisi"] in {"Waspada", "Kritis"}
    titles = {item["judul"] for item in result["temuan"]}
    assert "Mendekati batas toleransi" in titles
    assert "Drift makin cepat" in titles
    assert "Penyetelan kurang memulihkan" in titles


def test_diagnosa_classifies_stabil_for_low_drift_long_interval():
    X = build(_sample_raw(as_found=0.15, as_left=0.03, jam_pakai_per_bln=60.0, siklus_ke=4)[RAW]).iloc[0].to_dict()
    result = diagnosa(X, iv=18)

    assert result["kondisi"] == "Stabil"
    assert result["pembanding_ilac"]["model"] == "memperpanjang interval"
    assert result["pembanding_ilac"]["searah"] is True


def test_alasan_and_peringatan_cover_overdue_and_short_interval():
    X = build(_sample_raw(as_found=1.1, jam_pakai_per_bln=300.0, indeks_lingkungan=5)[RAW]).iloc[0].to_dict()
    reasons = alasan(X, iv=6)
    warning = peringatan(X, iv=6, hari=-5)

    assert any("melewati batas kesalahan maksimum" in r for r in reasons)
    assert any("lebih cepat dari praktik 12 bulan" in r for r in reasons)
    assert "Terlambat 5 hari" in warning
    assert len(AMBANG) == 12
