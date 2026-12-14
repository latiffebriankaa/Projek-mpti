import io
import json

import pytest
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import select

from app import config
from app.database import SessionLocal
from app.models import Produk, RiwayatDeteksi, SampelLatih
from app.services.training_data import simpan_sampel


def foto():
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), (210, 140, 70)).save(buffer, "JPEG")
    return buffer.getvalue()


def produk_baru(client, admin, kelas):
    response = client.post(
        "/api/produk",
        headers=admin,
        json={"nama": kelas, "nama_kelas": kelas, "harga": 1000, "stok": 5},
    )
    assert response.status_code == 201, response.text
    return response.json()


def unggah_sampel(client, headers, produk_id, content=None, box=(0.1, 0.1, 0.9, 0.9), capture_group=None,
                  content_type="image/jpeg"):
    data = {"foto": ("sample.jpg", content if content is not None else foto(), content_type),
            "produk_id": (None, str(produk_id)),
            "kotak": (None, json.dumps(box))}
    if capture_group is not None:
        data["capture_group"] = (None, capture_group)
    return client.post("/api/model/sampel", headers=headers, files=data)


def test_sample_requires_admin(client, admin, kasir):
    product = produk_baru(client, admin, "training_auth")
    image = foto()
    payload = {"foto": ("sample.jpg", image, "image/jpeg"),
               "produk_id": (None, str(product["id"])),
               "kotak": (None, json.dumps([0.1, 0.1, 0.9, 0.9]))}

    assert client.post("/api/model/sampel", files=payload).status_code == 401
    assert client.post("/api/model/sampel", headers=kasir, files=payload).status_code == 403
    response = client.post("/api/model/sampel", headers=admin, files=payload)

    assert response.status_code == 201, response.text
    assert response.json()["produk_id"] == product["id"]
    assert response.json()["kotak"] == [0.1, 0.1, 0.9, 0.9]
    photo_url = response.json()["foto"]
    assert client.get(photo_url).status_code == 401
    assert client.get(photo_url, headers=kasir).status_code == 403
    photo = client.get(photo_url, headers=admin)
    assert photo.status_code == 200 and photo.content == image


def test_sample_rejects_invalid_image_and_box(client, admin):
    product = produk_baru(client, admin, "training_invalid")
    before = set(config.FOTO_LATIH_DIR.iterdir())
    invalid_images = (
        (b"not an image", "image/jpeg"),
        (foto(), "text/plain"),
        (foto(), "image/png"),
    )
    for data, content_type in invalid_images:
        assert unggah_sampel(client, admin, product["id"], data, content_type=content_type).status_code in (400, 415)

    for box in ([0.1, 0.2, 0.9], [0.7, 0.1, 0.2, 0.9], [0, 0, 1, 1.1],
                [0.1, 0.1, 0.1, 0.9], [0.1, 0.1, float("nan"), 0.9]):
        assert unggah_sampel(client, admin, product["id"], box=box).status_code == 422

    dataset = client.get("/api/model/dataset", headers=admin).json()
    assert all(item["produk_id"] != product["id"] for item in dataset["kelas"])
    assert set(config.FOTO_LATIH_DIR.iterdir()) == before


def test_sample_rejects_oversize_or_inactive_product(client, admin):
    product = produk_baru(client, admin, "training_inactive")
    too_large = b"x" * (8 * 1024 * 1024 + 1)
    before = set(config.FOTO_LATIH_DIR.iterdir())

    assert unggah_sampel(client, admin, product["id"], too_large).status_code == 413
    client.delete(f"/api/produk/{product['id']}", headers=admin)
    assert unggah_sampel(client, admin, product["id"]).status_code == 404

    dataset = client.get("/api/model/dataset", headers=admin).json()
    assert all(item["produk_id"] != product["id"] for item in dataset["kelas"])
    assert set(config.FOTO_LATIH_DIR.iterdir()) == before


def test_capture_group_split_is_stable_across_products(client, admin):
    first = produk_baru(client, admin, "training_cross_product_one")
    second = produk_baru(client, admin, "training_cross_product_two")
    capture_group = "shared-capture-group"

    first_response = unggah_sampel(
        client, admin, first["id"], capture_group=capture_group
    )
    second_response = unggah_sampel(
        client, admin, second["id"], capture_group=capture_group
    )

    assert first_response.status_code == 201, first_response.text
    assert second_response.status_code == 201, second_response.text
    assert first_response.json()["split"] == second_response.json()["split"]
    assert first_response.json()["split"] in {"train", "val", "test"}


def test_sample_database_error_is_not_reported_as_success(client, admin, monkeypatch):
    product_data = produk_baru(client, admin, "training_db_error")
    before = set(config.FOTO_LATIH_DIR.iterdir())
    with SessionLocal() as db:
        product = db.get(Produk, product_data["id"])

        def database_error(*args, **kwargs):
            raise RuntimeError("database unavailable")

        monkeypatch.setattr(db, "commit", database_error)
        with pytest.raises(HTTPException) as error:
            simpan_sampel(db, product, foto(), "image/jpeg", [0.1, 0.1, 0.9, 0.9], "database-error")

    assert error.value.status_code == 500
    assert set(config.FOTO_LATIH_DIR.iterdir()) == before


def test_dataset_readiness_counts_labels_by_class(client, admin):
    first = produk_baru(client, admin, "training_ready_one")
    second = produk_baru(client, admin, "training_ready_two")
    for capture_group in (
        "group-0",
        "group-1",
        "group-7",
    ):
        response = unggah_sampel(client, admin, first["id"], capture_group=capture_group)
        assert response.status_code == 201, response.text
    unggah_sampel(client, admin, second["id"], capture_group="burst-two-0")

    dataset = client.get("/api/model/dataset", headers=admin)

    assert dataset.status_code == 200
    by_id = {item["produk_id"]: item for item in dataset.json()["kelas"]}
    assert by_id[first["id"]]["jumlah_berlabel"] == 3
    assert by_id[first["id"]]["split"] == {"train": 1, "val": 1, "test": 1}
    assert by_id[first["id"]]["peringatan"] == []
    assert by_id[second["id"]]["jumlah_berlabel"] == 1
    assert by_id[second["id"]]["split"]["test"] == 0
    assert by_id[second["id"]]["peringatan"]
    assert dataset.json()["siap"] is False
    assert dataset.json()["peringatan"]


def test_dataset_readiness_requires_a_valid_test_sample(client, admin):
    product = produk_baru(client, admin, "training_invalid_test")
    for capture_group in ("group-0", "group-1", "group-7"):
        response = unggah_sampel(
            client, admin, product["id"], capture_group=capture_group
        )
        assert response.status_code == 201, response.text

    with SessionLocal() as db:
        test_sample = db.scalar(select(SampelLatih).where(
            SampelLatih.produk_id == product["id"],
            SampelLatih.split == "test",
        ))
        test_sample.label_status = "invalid"
        db.commit()

    dataset = client.get("/api/model/dataset", headers=admin).json()
    item = next(item for item in dataset["kelas"] if item["produk_id"] == product["id"])
    assert item["jumlah_sampel"] == 3
    assert item["jumlah_berlabel"] == 2
    assert item["split"]["test"] == 0
    assert item["peringatan"]
    assert dataset["siap"] is False


def test_detection_photo_requires_owner_or_admin(client, admin, kasir):
    client.post(
        "/api/pengguna",
        headers=admin,
        json={"nama": "Kasir Lain", "nama_pengguna": "training_other_cashier", "kata_sandi": "rahasia1"},
    ).json()
    other = client.post(
        "/api/auth/login",
        json={"nama_pengguna": "training_other_cashier", "kata_sandi": "rahasia1"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other['token']}"}

    detection = client.post(
        "/api/deteksi", headers=kasir, files={"foto": ("tray.jpg", foto(), "image/jpeg")}
    ).json()
    photo_url = detection["foto"]

    assert photo_url == f"/api/deteksi/{detection['riwayat_id']}/foto"
    assert client.get(photo_url).status_code == 401
    assert client.get(photo_url, headers=other_headers).status_code == 404
    assert client.get(photo_url, headers=kasir).status_code == 200
    assert client.get(photo_url, headers=admin).status_code == 200
    with SessionLocal() as db:
        stored_photo = db.get(RiwayatDeteksi, detection["riwayat_id"]).foto
    assert client.get(stored_photo).status_code == 404
