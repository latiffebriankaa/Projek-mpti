# KasirVision (versi 2)

Kasir pintar berbasis web: foto nampan → deteksi YOLO → total belanja → transaksi, stok, laporan.
Arsitektur: **React (frontend/dist) + FastAPI (backend) + PostgreSQL**, HTTPS lewat Caddy.

## Struktur
- `backend/` FastAPI, SQLAlchemy, pengujian (`pytest`)
- `training/` skrip dataset dan pelatihan YOLO
- `models/` letakkan `best.pt` di sini
- `frontend/` aplikasi React (build ke `frontend/dist`)
- `deploy/Caddyfile`, `docker-compose.yml`, `.env.example`

## Menjalankan lokal (tanpa Docker, SQLite)
    # 1. Backend
    cd backend && pip install -r requirements.txt
    uvicorn app.main:app --reload          # http://localhost:8000 (akun development: admin/admin123, kasir/kasir123)
    pytest -q

    # 2. Frontend (pengembangan, hot reload; permintaan /api diteruskan ke port 8000)
    cd frontend && npm install && npm run dev      # http://localhost:5173

    # 3. Frontend (build, dilayani langsung oleh backend di http://localhost:8000)
    cd frontend && npm run build

## Alur layar (mengikuti desain Figma)
Masuk petugas (sekali per perangkat) lalu: Splash, Selamat Datang, Belanja Jadi Lebih Mudah, Cara Menggunakan,
Pemindaian Produk, Periksa Pesanan dan Pembayaran (QRIS simulasi atau tunai), Pembayaran Berhasil.
Menu petugas (`/petugas`): produk, stok, transaksi, laporan, riwayat deteksi, pengguna.
Halaman petugas tidak ada di desain Figma, jadi dibuat dengan gaya visual yang sama dan dapat diganti.
Font Poppins dimuat dari Google Fonts; tanpa internet tampilan memakai font sistem.

## Deploy di VPS (Docker)
1. Arahkan domain/subdomain ke IP server (HTTPS wajib agar kamera berfungsi).
2. `cp .env.example .env`, isi `DOMAIN`, `DB_PASSWORD`, `SECRET_KEY`, dan password akun awal.
3. Bangun frontend: `cd frontend && npm install && npm run build` (hasil build sudah disertakan di `frontend/dist`).
4. `docker compose up -d --build`
5. Masuk memakai password akun awal dari `.env`, lalu ganti sandi. Setelah akun asli dibuat, set `SEED_AWAL=0`.

## Memakai Supabase
Isi `KV_DATABASE_URL` di `.env` dengan alamat pooler Supabase (wilayah Singapura), lalu hapus layanan `db`
dari `docker-compose.yml` (dan `depends_on`-nya). Autentikasi tetap memakai JWT milik aplikasi.

## Mode YOLO
1. Latih model (`training/`), simpan sebagai `models/best.pt`.
2. Set `DETEKSI_MODE=yolo` dan `INSTALL_YOLO=1`, bangun ulang image.

## Mode deteksi langsung dan stok tertahan

Halaman kasir (`/scan`) menyalakan kamera otomatis. Browser memantau perubahan gambar; ketika isi nampan berubah lalu diam sekitar 1,3 detik, satu bingkai dikirim ke `POST /api/deteksi?simpan=false`. Hasilnya langsung mengisi keranjang. Tombol "Pindai Sekarang", "Pindai otomatis" (centang) dan "Unggah foto" tetap tersedia sebagai cadangan.

Stok tertahan: setiap perubahan keranjang disinkronkan ke `POST /api/keranjang/sinkron` (per sesi). Stok yang tampil (`tersedia = stok - tertahan`) berkurang selama barang ada di nampan, tetapi `produk.stok` baru berubah saat pembayaran dikonfirmasi. Tahanan dilepas otomatis bila ditinggalkan lebih dari `KV_TAHAN_MENIT` menit (bawaan 5), atau lewat `DELETE /api/keranjang/{sesi}` saat sesi direset.

Halaman admin: login baru, sidebar gelap, dan Dashboard (kartu ringkasan serta grafik penjualan 7/14/30 hari).

## Keamanan transaksi dan data training

- Setiap permintaan transaksi dari frontend memakai `Idempotency-Key`; retry jaringan tidak membuat transaksi ganda.
- Stok dikunci saat transaksi diproses agar dua kasir tidak dapat menjual barang yang sama melebihi stok.
- Admin dapat mengoreksi hasil deteksi pada menu **Deteksi**. Koreksi otomatis ditandai sebagai kandidat data training.
- Mode produksi mewajibkan `KV_SECRET_KEY` dan password akun awal yang tidak boleh memakai nilai bawaan.
