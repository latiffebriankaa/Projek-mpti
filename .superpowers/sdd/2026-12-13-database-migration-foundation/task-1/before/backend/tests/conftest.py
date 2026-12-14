import os
import shutil
import tempfile

_tmp = tempfile.mkdtemp(prefix="kv_test_")
os.environ["KV_DATA_DIR"] = _tmp
os.environ["KV_BCRYPT_ROUNDS"] = "4"
os.environ["KV_DETEKSI_MODE"] = "simulasi"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
    shutil.rmtree(_tmp, ignore_errors=True)


def _masuk(client, user, sandi):
    r = client.post("/api/auth/login", json={"nama_pengguna": user, "kata_sandi": sandi})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture(scope="session")
def admin(client):
    return _masuk(client, "admin", "admin123")


@pytest.fixture(scope="session")
def kasir(client):
    return _masuk(client, "kasir", "kasir123")
