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
    python -m app.migrate upgrade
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
Font Poppins sudah dibundel lewat `@fontsource/poppins` (tidak memerlukan internet). Keadaan tambahan di kiosk: kamera ditolak, produk perlu diperiksa, QRIS kedaluwarsa (5 menit), dan dialog "Masih di sini?" setelah 2 menit tanpa aktivitas.

## Deploy di VPS (Docker)
1. Arahkan domain/subdomain ke IP server (HTTPS wajib agar kamera berfungsi).
2. `cp .env.example .env`, isi `DOMAIN`, `DB_PASSWORD`, `SECRET_KEY`, dan password akun awal.
3. Bangun frontend: `cd frontend && npm install && npm run build` (hasil build sudah disertakan di `frontend/dist`).
4. `docker compose up -d --build`
5. Masuk memakai password akun awal dari `.env`, lalu ganti sandi. Setelah akun asli dibuat, set `SEED_AWAL=0`.

### Instalasi lama

Sebelum upgrade aplikasi, hentikan backend dan buat backup database yang dapat dipulihkan
(misalnya salin file SQLite, atau gunakan `pg_dump` untuk PostgreSQL). Jalankan perintah
berikut dari direktori `backend` dengan `KV_DATABASE_URL` yang menunjuk ke database lama:

    python -m app.migrate stamp
    python -m app.migrate upgrade

Perintah `stamp` memeriksa bahwa tabel, kolom, tipe, indeks, dan foreign key cocok dengan
baseline sebelum mencatat revisi awal. Perintah ini tidak membuat ulang tabel atau mengubah
baris yang ada. Jika pemeriksaan gagal, jangan lanjutkan upgrade; pulihkan backup atau
selesaikan ketidakcocokan skema terlebih dahulu. Database baru cukup menjalankan `upgrade`.

## Memakai Supabase
Isi `KV_DATABASE_URL` di `.env` dengan alamat pooler Supabase (wilayah Singapura), lalu hapus layanan `db`
dari `docker-compose.yml` (dan `depends_on`-nya). Autentikasi tetap memakai JWT milik aplikasi.

## Mode YOLO
1. Latih model (`training/`), simpan sebagai `models/best.pt`.
2. Set `DETEKSI_MODE=yolo` dan `INSTALL_YOLO=1`, bangun ulang image.

## Mode deteksi langsung dan stok tertahan

Halaman kasir (`/scan`) menyalakan kamera otomatis. Browser memantau perubahan gambar; ketika isi nampan berubah lalu diam sekitar 1,3 detik, satu bingkai dikirim ke `POST /api/deteksi?simpan=false`. Hasilnya langsung mengisi keranjang. Tombol "Pindai Sekarang", "Pindai otomatis" (centang) dan "Unggah foto" tetap tersedia sebagai cadangan.

Stok tertahan: setiap perubahan keranjang disinkronkan ke `POST /api/keranjang/sinkron` (per sesi). Stok yang tampil (`tersedia = stok - tertahan`) berkurang selama barang ada di nampan, tetapi `produk.stok` baru berubah saat pembayaran dikonfirmasi. Tahanan keranjang dilepas otomatis bila ditinggalkan lebih dari `KV_TAHAN_MENIT` menit (bawaan 5), atau lewat `DELETE /api/keranjang/{sesi}` saat sesi direset. Tahanan pembayaran tidak mengikuti timer keranjang; hanya dilepas setelah status terminal Midtrans diverifikasi.

Halaman admin: login baru, sidebar gelap, dan Dashboard (kartu ringkasan serta grafik penjualan 7/14/30 hari).

## Keamanan transaksi dan data training

- Setiap permintaan transaksi dari frontend memakai `Idempotency-Key`; retry jaringan tidak membuat transaksi ganda.
- Stok dikunci saat transaksi diproses agar dua kasir tidak dapat menjual barang yang sama melebihi stok.
- Admin dapat mengoreksi hasil deteksi pada menu **Deteksi**. Koreksi otomatis ditandai sebagai kandidat data training.
- Mode produksi mewajibkan `KV_SECRET_KEY` dan password akun awal yang tidak boleh memakai nilai bawaan.

## Checkpoint implementasi

Sudah diselesaikan:

- Fondasi migrasi database Alembic dan migrasi dijalankan sebelum backend melayani permintaan.
- Pengumpulan sampel YOLO berlabel, kesiapan dataset, layar pendaftaran kamera, worker training latar belakang, versi model, evaluasi, aktivasi manual, status, dan rollback.
- Deteksi dengan keyakinan rendah atau kelas tak dikenal ditampilkan untuk ditinjau dan tidak otomatis masuk ke keranjang.
- Fondasi pembayaran: transaksi Snap tercatat sebagai pending, stok ditahan tanpa dikurangi, pembayaran tunai tetap berjalan, dan layar admin membedakan status pending.
- Adapter checkout Snap Sandbox, session checkout persisten untuk retry idempotensi, state aman saat timeout provider, dan migrasi additive `0005_midtrans_snap_session`.
- Callback Midtrans memvalidasi signature, order, dan nominal; notifikasi sukses wajib dikonfirmasi ulang ke API status provider sebelum stok dikurangi karena status transaksi/fraud tidak tercakup signature; endpoint status dibatasi ke kasir pemilik/admin; settlement idempoten mengurangi stok sekali.
- Rekonsiliasi on-demand memeriksa status pending/tidak pasti, termasuk retry idempotensi. Hold tetap ada jika provider tidak dapat memverifikasi; tidak ada worker periodik.
- Seluruh perubahan saat ini lulus **101 tes backend**; build frontend lulus pada checkpoint sebelumnya.

Belum diselesaikan:

- UI redirect/poll status checkout Snap dan refund penuh.
- Menu harian/profil toko, pencatatan barang susut, rekonsiliasi shift, dan struk terperinci.

Tes backend memakai provider mock dan database sementara. Belum tervalidasi: notifikasi Sandbox sungguhan, PostgreSQL row-lock, build Docker/Compose, training YOLO dengan GPU/dataset toko, serta alur kamera/nampan campuran. Endpoint status menanyakan status Midtrans untuk pembayaran pending; UI yang akan dibuat sebaiknya tidak melakukan polling terlalu rapat. Untuk aktivasi model, pastikan artefak model tersimpan tersedia; pemulihan saat artefak aktif hilang masih perlu diperkuat.

### Checkpoint untuk melanjutkan pekerjaan (14 Desember 2026)

**Posisi sekarang:** backend pembayaran Midtrans Task 1–3 selesai. Task 3 memvalidasi signature, `order_id`, nominal, status code dan fraud status. Karena `transaction_status` dan `fraud_status` tidak dilindungi signature, setiap notifikasi sukses juga diverifikasi melalui status API Midtrans sebelum stok berubah. Jika provider belum mengonfirmasi sukses atau tidak dapat dihubungi, pembayaran tetap pending dan stok tetap tertahan. Jangan mengubahnya menjadi sukses hanya berdasarkan redirect browser atau payload callback.

**Perubahan terakhir:** `backend/app/routers/pembayaran.py`, `backend/app/services/pembayaran_midtrans.py`, dan `backend/tests/test_midtrans_notifications.py`. Tes baru memastikan callback sukses diverifikasi ke provider; tes balapan juga memastikan notifikasi terlambat tidak melewati pemeriksaan tersebut. Rincian implementasi/keputusan ada di `docs/superpowers/plans/2026-12-13-midtrans-snap-sandbox.md` dan `.superpowers/sdd/2026-12-13-midtrans-snap-sandbox/progress.md`.

**Verifikasi terakhir:** dari direktori `backend`, `python -m pytest -q tests/test_midtrans_notifications.py tests/test_midtrans_provider.py` — 43 lulus; `python -m pytest -q` — **101 lulus**, dengan dua warning deprecation dari dependensi. Belum ada verifikasi Midtrans Sandbox nyata atau PostgreSQL.

**Urutan lanjut yang disepakati:**
1. Task 4: sambungkan pilihan Snap di UI checkout ke `POST /api/transaksi`, redirect ke `redirect_url`, lalu buat halaman kembali yang membaca `GET /api/pembayaran/{transaksi_id}/status`. Jangan tampilkan pembayaran berhasil sebelum backend melaporkan `berhasil`; polling jangan terlalu rapat.
2. Jalankan `npm run build` dari `frontend` dan uji alur Sandbox; jika callback tidak datang, status harus tetap pending sampai backend berhasil memverifikasi ke provider.
3. Task 5: implementasikan refund penuh dengan status refund tersimpan dan konfirmasi provider/admin; jangan menganggap permintaan refund berarti uang sudah kembali, dan jangan otomatis mengembalikan stok barang susut.
4. Setelah itu, lanjutkan fitur operasional toko yang tercantum di bagian “Belum diselesaikan”.

**Cara menjalankan lokal:** ikuti bagian “Menjalankan lokal” di atas. Untuk pembayaran tunai dan tes otomatis tidak perlu key Midtrans. Checkout Sandbox nyata perlu `KV_MIDTRANS_SERVER_KEY`, `KV_MIDTRANS_CLIENT_KEY`, dan `KV_MIDTRANS_IS_PRODUCTION=0` di `.env` lokal; jangan kirim key lewat chat atau commit `.env`. Belum ada klaim bahwa seluruh fitur aplikasi selesai: UI Snap dan refund masih belum dikerjakan.

## Kredensial Midtrans Sandbox

Kredensial belum diperlukan untuk menjalankan aplikasi dengan pembayaran tunai atau tes otomatis; tes provider memakai SDK mock. Untuk checkout Snap Sandbox sungguhan, salin Server Key dan Client Key dari dashboard Sandbox ke file `.env` lokal:

    KV_MIDTRANS_SERVER_KEY=
    KV_MIDTRANS_CLIENT_KEY=
    KV_MIDTRANS_IS_PRODUCTION=0

Jangan isi file `.env` dengan kredensial Live, kirim kunci ke chat, atau commit file tersebut. Server Key hanya diteruskan ke container backend dan tidak pernah dikirim ke browser. Tanpa Server Key, hanya permintaan checkout Snap yang gagal secara eksplisit; pembayaran tunai tetap berfungsi. Mode Live ditolak oleh aplikasi.
