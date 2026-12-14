import io

from PIL import Image


def foto(warna=(200, 120, 60)):
    b = io.BytesIO()
    Image.new("RGB", (320, 240), warna).save(b, "JPEG")
    return b.getvalue()


def produk_baru(client, admin, kelas, harga=5000, stok=10):
    r = client.post("/api/produk", headers=admin, json={"nama": kelas, "nama_kelas": kelas, "harga": harga, "stok": stok, "stok_minimum": 2})
    assert r.status_code == 201, r.text
    return r.json()


def test_login_dan_peran(client, admin, kasir):
    assert client.post("/api/auth/login", json={"nama_pengguna": "admin", "kata_sandi": "salah"}).status_code == 401
    assert client.get("/api/produk").status_code == 401
    assert client.get("/api/pengguna", headers=kasir).status_code == 403
    assert client.get("/api/laporan/ringkasan", headers=kasir).status_code == 403
    assert client.get("/api/pengguna", headers=admin).status_code == 200


def test_crud_produk(client, admin, kasir):
    p = produk_baru(client, admin, "uji_crud", 4000, 7)
    assert p["stok"] == 7
    assert client.post("/api/produk", headers=admin, json={"nama": "x", "nama_kelas": "uji_crud", "harga": 1}).status_code == 409
    assert client.post("/api/produk", headers=kasir, json={"nama": "x", "nama_kelas": "abc", "harga": 1}).status_code == 403
    assert client.post("/api/produk", headers=admin, json={"nama": "x", "nama_kelas": "Huruf Besar", "harga": 1}).status_code == 422
    assert client.patch(f"/api/produk/{p['id']}", headers=admin, json={"harga": 4500}).json()["harga"] == 4500
    client.delete(f"/api/produk/{p['id']}", headers=admin)
    assert p["id"] not in [x["id"] for x in client.get("/api/produk", headers=kasir).json()]


def test_deteksi(client, kasir):
    r = client.post("/api/deteksi", headers=kasir, files={"foto": ("a.jpg", foto(), "image/jpeg")})
    assert r.status_code == 200
    d = r.json()
    assert d["mode"] == "simulasi" and d["kotak"] and d["item"]
    r2 = client.post("/api/deteksi", headers=kasir, files={"foto": ("a.jpg", foto(), "image/jpeg")}).json()
    assert [k["kelas"] for k in r2["kotak"]] == [k["kelas"] for k in d["kotak"]]
    assert client.post("/api/deteksi", headers=kasir, files={"foto": ("a.txt", b"hai", "text/plain")}).status_code == 415
    assert client.post("/api/deteksi", headers=kasir, files={"foto": ("a.jpg", b"bukan gambar", "image/jpeg")}).status_code == 400


def test_transaksi_tunai_dan_stok(client, admin, kasir):
    p = produk_baru(client, admin, "uji_trx", 5000, 10)
    stok = lambda: next(x for x in client.get("/api/produk", headers=kasir).json() if x["id"] == p["id"])["stok"]
    # uang kurang
    r = client.post("/api/transaksi", headers=kasir, json={"item": [{"produk_id": p["id"], "jumlah": 3}], "uang_diterima": 1000})
    assert r.status_code == 400 and stok() == 10
    # sukses, item sama digabung
    r = client.post("/api/transaksi", headers=kasir, json={"item": [{"produk_id": p["id"], "jumlah": 2}, {"produk_id": p["id"], "jumlah": 1}], "uang_diterima": 20000})
    assert r.status_code == 201
    t = r.json()
    assert t["total"] == 15000 and t["kembalian"] == 5000 and len(t["item"]) == 1 and stok() == 7
    # harga berubah tidak mengubah riwayat
    client.patch(f"/api/produk/{p['id']}", headers=admin, json={"harga": 9000})
    assert client.get(f"/api/transaksi/{t['id']}", headers=kasir).json()["item"][0]["harga_satuan"] == 5000


def test_stok_tidak_cukup_dan_rollback(client, admin, kasir):
    a = produk_baru(client, admin, "uji_rb_a", 1000, 5)
    b = produk_baru(client, admin, "uji_rb_b", 1000, 1)
    r = client.post("/api/transaksi", headers=kasir, json={"item": [{"produk_id": a["id"], "jumlah": 2}, {"produk_id": b["id"], "jumlah": 3}], "uang_diterima": 99999})
    assert r.status_code == 409
    sisa = {x["id"]: x["stok"] for x in client.get("/api/produk", headers=kasir).json()}
    assert sisa[a["id"]] == 5 and sisa[b["id"]] == 1  # tidak ada yang terpotong


def test_batal_transaksi(client, admin, kasir):
    p = produk_baru(client, admin, "uji_batal", 2000, 4)
    t = client.post("/api/transaksi", headers=kasir, json={"item": [{"produk_id": p["id"], "jumlah": 4}], "metode_bayar": "qris_simulasi"}).json()
    assert client.post(f"/api/transaksi/{t['id']}/batal", headers=kasir, json={"alasan": "salah input"}).status_code == 403
    assert client.post(f"/api/transaksi/{t['id']}/batal", headers=admin, json={"alasan": "salah input"}).status_code == 409
    assert client.post(f"/api/transaksi/{t['id']}/refund", headers=kasir, json={"alasan": "salah input"}).status_code == 403
    ref = client.post(f"/api/transaksi/{t['id']}/refund", headers=admin, json={"alasan": "salah input", "kondisi_barang": "layak_jual"})
    assert ref.status_code == 200 and ref.json()["pembayaran"]["refund"]["status"] == "manual_perlu_diproses"
    konf = client.post(f"/api/transaksi/{t['id']}/refund/konfirmasi", headers=admin, json={})
    assert konf.status_code == 200 and konf.json()["pembayaran"]["refund"]["status"] == "manual_berhasil"
    assert client.post(f"/api/transaksi/{t['id']}/refund", headers=admin, json={"alasan": "lagi"}).status_code == 409
    assert next(x for x in client.get("/api/produk", headers=kasir).json() if x["id"] == p["id"])["stok"] == 4


def test_invarian_stok(client, admin):
    p = produk_baru(client, admin, "uji_inv", 1000, 3)
    client.post("/api/stok/masuk", headers=admin, json={"produk_id": p["id"], "jumlah": 5})
    client.post("/api/stok/penyesuaian", headers=admin, json={"produk_id": p["id"], "stok_baru": 6, "catatan": "opname"})
    riw = client.get(f"/api/stok/riwayat?produk_id={p['id']}", headers=admin).json()
    stok = next(x for x in client.get("/api/produk", headers=admin).json() if x["id"] == p["id"])["stok"]
    assert riw[0]["stok_setelah"] == stok == 6


def test_laporan(client, admin):
    p = produk_baru(client, admin, "uji_lap", 1000, 2)  # stok 2, min 2 -> menipis
    l = client.get("/api/laporan/ringkasan", headers=admin).json()
    assert l["jumlah_transaksi"] >= 1 and l["omzet"] > 0 and len(l["harian"]) == 7 and l["terlaris"]
    assert p["id"] in [x["id"] for x in l["stok_menipis"]]
    assert client.get("/api/laporan/ringkasan?dari=2026-02-01&sampai=2026-01-01", headers=admin).status_code == 400
    assert "id,waktu" in client.get("/api/laporan/ekspor.csv", headers=admin).text


def test_pengguna(client, admin):
    me = client.get("/api/auth/saya", headers=admin).json()
    assert client.patch(f"/api/pengguna/{me['id']}", headers=admin, json={"aktif": False}).status_code == 409
    r = client.post("/api/pengguna", headers=admin, json={"nama": "Baru", "nama_pengguna": "baru1", "kata_sandi": "rahasia1"})
    assert r.status_code == 201
    assert client.post("/api/pengguna", headers=admin, json={"nama": "B", "nama_pengguna": "baru1", "kata_sandi": "rahasia1"}).status_code == 409
    client.patch(f"/api/pengguna/{r.json()['id']}", headers=admin, json={"aktif": False})
    assert client.post("/api/auth/login", json={"nama_pengguna": "baru1", "kata_sandi": "rahasia1"}).status_code == 401


def test_deteksi_langsung_tidak_menyimpan(client, admin, kasir):
    sebelum = len(client.get("/api/deteksi/riwayat?limit=200", headers=admin).json())
    r = client.post("/api/deteksi?simpan=false", headers=kasir, files={"foto": ("a.jpg", foto(), "image/jpeg")})
    assert r.status_code == 200 and r.json()["riwayat_id"] is None and r.json()["foto"] is None
    assert len(client.get("/api/deteksi/riwayat?limit=200", headers=admin).json()) == sebelum


def test_koreksi_deteksi_disimpan_sebagai_data_latih(client, admin, kasir):
    p = produk_baru(client, admin, "uji_koreksi", 1000, 5)
    r = client.post("/api/deteksi", headers=kasir, files={"foto": ("a.jpg", foto(), "image/jpeg")}).json()
    koreksi = client.patch(
        f"/api/deteksi/{r['riwayat_id']}/koreksi",
        headers=kasir,
        json={"item": [{"produk_id": p["id"], "jumlah": 2, "sumber": "deteksi"}]},
    )
    assert koreksi.status_code == 200
    assert koreksi.json()["dipakai_latih"] is True
    assert koreksi.json()["hasil_akhir"] == [{"produk_id": p["id"], "nama_kelas": "uji_koreksi", "jumlah": 2}]


def test_transaksi_idempotent(client, admin, kasir):
    p = produk_baru(client, admin, "uji_idempoten", 2500, 5)
    payload = {"item": [{"produk_id": p["id"], "jumlah": 2}], "uang_diterima": 5000}
    headers = {**kasir, "Idempotency-Key": "transaksi-uji-1"}
    pertama = client.post("/api/transaksi", headers=headers, json=payload)
    kedua = client.post("/api/transaksi", headers=headers, json=payload)
    assert pertama.status_code == 201 and kedua.status_code == 201
    assert pertama.json()["id"] == kedua.json()["id"]
    assert next(x for x in client.get("/api/produk", headers=kasir).json() if x["id"] == p["id"])["stok"] == 3

    beda = client.post("/api/transaksi", headers=headers,
                       json={"item": [{"produk_id": p["id"], "jumlah": 1}], "uang_diterima": 2500})
    assert beda.status_code == 409


def test_stok_tertahan(client, admin, kasir):
    p = produk_baru(client, admin, "uji_tahan", 4000, 5)
    cari = lambda: next(x for x in client.get("/api/produk", headers=kasir).json() if x["id"] == p["id"])
    s1, s2 = "sesi-satu-aaaa", "sesi-dua-bbbb"
    # keranjang 1 menahan 3: stok asli tetap 5, yang tersedia tinggal 2
    r = client.post("/api/keranjang/sinkron", headers=kasir, json={"sesi": s1, "item": [{"produk_id": p["id"], "jumlah": 3}]})
    assert r.status_code == 200 and r.json()["item"][0]["ditahan"] == 3
    assert cari()["stok"] == 5 and cari()["tertahan"] == 3 and cari()["tersedia"] == 2
    # keranjang 2 meminta 4, hanya 2 yang bisa ditahan
    r = client.post("/api/keranjang/sinkron", headers=kasir, json={"sesi": s2, "item": [{"produk_id": p["id"], "jumlah": 4}]})
    assert r.json()["item"][0]["ditahan"] == 2 and cari()["tersedia"] == 0
    # keranjang 2 tidak boleh membayar lebih dari yang tersedia baginya
    r = client.post("/api/transaksi", headers=kasir, json={"item": [{"produk_id": p["id"], "jumlah": 4}], "uang_diterima": 99999, "sesi": s2})
    assert r.status_code == 409 and cari()["stok"] == 5
    # keranjang 1 membayar: stok sungguhan berkurang 3 dan tahanannya lepas
    r = client.post("/api/transaksi", headers=kasir, json={"item": [{"produk_id": p["id"], "jumlah": 3}], "uang_diterima": 99999, "sesi": s1})
    assert r.status_code == 201 and cari()["stok"] == 2 and cari()["tertahan"] == 2
    # keranjang 2 ditinggalkan dan dilepas: stok kembali tersedia
    assert client.delete(f"/api/keranjang/{s2}", headers=kasir).json()["dilepas"] == 1
    assert cari()["tertahan"] == 0 and cari()["tersedia"] == 2


def test_stok_tertahan_kedaluwarsa(client, admin, kasir, monkeypatch):
    from app import config
    p = produk_baru(client, admin, "uji_tahan_exp", 1000, 4)
    cari = lambda: next(x for x in client.get("/api/produk", headers=kasir).json() if x["id"] == p["id"])
    client.post("/api/keranjang/sinkron", headers=kasir, json={"sesi": "sesi-kadaluarsa-1", "item": [{"produk_id": p["id"], "jumlah": 4}]})
    assert cari()["tersedia"] == 0
    monkeypatch.setattr(config, "TAHAN_MENIT", -1)  # semua tahanan dianggap sudah lewat batas
    assert cari()["tertahan"] == 0 and cari()["tersedia"] == 4
