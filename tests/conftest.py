"""Pytest fixtures: isolated temporary SQLite DB, env configuration, and role-authenticated clients."""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def api_module(tmp_path, monkeypatch):
    """Reload config & api modules against a clean temporary SQLite database."""
    db_file = tmp_path / "test_kalibrasi.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("JWT_SECRET", "test-secret-key-at-least-32-bytes-long-012345")
    monkeypatch.setenv("JWT_EXPIRE_HOURS", "2")
    monkeypatch.setenv("SEED_USERS", "1")
    monkeypatch.setenv("DEMO_TEKNISI_PASSWORD", "teknisi123")
    monkeypatch.setenv("DEMO_PENYELIA_PASSWORD", "penyelia123")
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "admin123")

    import config

    importlib.reload(config)
    import api

    importlib.reload(api)
    api.gagal.clear()
    return api


@pytest.fixture()
def client(api_module):
    with TestClient(api_module.app) as c:
        yield c


def auth_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/login", json={"username": username, "password": password})
    assert resp.status_code == 200, f"Login failed for {username}: {resp.text}"
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def penyelia_headers(client: TestClient) -> dict[str, str]:
    return auth_headers(client, "penyelia", "penyelia123")


@pytest.fixture()
def teknisi_headers(client: TestClient) -> dict[str, str]:
    return auth_headers(client, "teknisi", "teknisi123")


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    return auth_headers(client, "admin", "admin123")
