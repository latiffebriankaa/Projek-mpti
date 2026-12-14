# KasirVision Functional Demo Implementation Roadmap

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a working KasirVision demo with real camera capture, YOLO training/inference, cashier and stock flows, and Midtrans Snap Sandbox payments.

**Architecture:** Keep the existing React, FastAPI, SQLAlchemy, and PostgreSQL stack and the one-installation-per-store model. Establish database migrations first; then deliver CV and payment workflows as separate, testable workstreams, followed by store-operation features and an end-to-end demo gate.

**Tech Stack:** React 18, Vite, FastAPI, SQLAlchemy 2, PostgreSQL (SQLite for development/tests), Ultralytics YOLO, Docker Compose, Midtrans Snap Sandbox.

**Spec:** [../specs/2026-12-13-kasirvision-roadmap-design.md](../specs/2026-12-13-kasirvision-roadmap-design.md)

## Global Constraints

- Kamera, penyimpanan data, pelatihan, dan inferensi benar-benar aktif; tidak ada progres training atau hasil deteksi palsu yang ditampilkan sebagai nyata.
- Midtrans memakai Sandbox pada fase demo; kredensial Live dan pembayaran Live tidak digunakan.
- Setiap toko menggunakan satu instalasi dan database terpisah; tidak ada multi-tenancy pada satu instalasi.
- Produk baru tetap dapat dijual manual sebelum modelnya siap; model kandidat hanya aktif setelah evaluasi.
- Pelatihan tidak diwajibkan setiap kali menu berubah; produk yang sudah dikenal model dapat diaktif/nonaktifkan lewat Menu Hari Ini.
- Stok hanya berkurang setelah pembayaran tunai dikonfirmasi atau pembayaran Midtrans terverifikasi berhasil; stok pesanan tertunda ditahan sampai pembayaran selesai atau kedaluwarsa.
- Refund fase demo hanya penuh; refund Midtrans hanya ditandai selesai setelah provider mengonfirmasi, dan metode yang tidak memenuhi syarat diproses manual serta dicatat.
- Jangan menambahkan loyalty, delivery, atau pemesanan online ke lingkup ini.

## Review Focus

- Database toko lama berisi transaksi saat migrasi pertama dijalankan — uji baseline/stamp dan upgrade tanpa kehilangan data pada `2026-12-13-database-migration-foundation.md`.
- Foto training memiliki format atau kotak label tidak valid — uji penolakan di `2026-12-13-kasirvision-cv-training.md`.
- Worker gagal atau file model kandidat rusak — uji model aktif tidak berubah di `2026-12-13-kasirvision-cv-training.md`.
- Notifikasi pembayaran duplikat, tidak valid, atau terlambat datang — uji stok tidak terpotong dua kali dan status pembayaran tetap konsisten di `2026-12-13-midtrans-snap-sandbox.md`.
- Refund provider belum selesai atau barang kembali dalam kondisi tidak layak — uji status refund dan stok tidak mengklaim hasil yang belum terjadi di `2026-12-13-midtrans-snap-sandbox.md` dan `2026-12-13-kasirvision-store-operations.md`.

---

## Urutan Eksekusi

### Phase 1 — Database migration foundation

Rencana: [2026-12-13-database-migration-foundation.md](2026-12-13-database-migration-foundation.md)

- [ ] Implementasikan Alembic dan baseline schema sebelum menambah tabel/kolom fitur.
- [ ] Uji database baru dan database lama yang sudah berisi data.

**Syarat keluar:** `alembic upgrade head` berjalan pada database baru; database lama dapat di-stamp setelah backup dan pemeriksaan tanpa menghapus data; migration berikutnya diterapkan satu kali.

### Phase 2 — CV enrollment, training, and model lifecycle

Rencana: [2026-12-13-kasirvision-cv-training.md](2026-12-13-kasirvision-cv-training.md)

- [ ] Tambahkan capture contoh satu produk, label kotak pada frame terpilih, dataset readiness, dan Menu Hari Ini.
- [ ] Tambahkan worker training nyata, evaluasi, versi model, aktivasi/rollback, serta fallback manual.
- [ ] Jalankan preflight durasi dan memori training di lingkungan Docker target menggunakan data toko yang representatif.

**Syarat keluar:** model kandidat dibuat dari data berlabel nyata, dievaluasi pada data uji yang tidak bocor dari training, dan tidak menggantikan model aktif sebelum lulus.

### Phase 3 — Midtrans Snap Sandbox and refunds

Rencana: [2026-12-13-midtrans-snap-sandbox.md](2026-12-13-midtrans-snap-sandbox.md)

- [ ] Tambahkan state transaksi/pembayaran tertunda, Snap token/redirect, webhook terverifikasi, dan reservasi stok yang mengikuti masa berlaku pembayaran.
- [ ] Tambahkan refund penuh, status refund, dan fallback refund manual untuk metode yang tidak memenuhi syarat Midtrans.

**Syarat keluar:** pembayaran hanya sukses setelah status provider terverifikasi; retry/notifikasi berulang tidak menggandakan stok atau refund.

### Phase 4 — Store operations

Rencana: [2026-12-13-kasirvision-store-operations.md](2026-12-13-kasirvision-store-operations.md)

- [ ] Tambahkan stok rusak/kedaluwarsa, tutup shift dan rekonsiliasi kas, profil toko, serta struk terperinci.

**Syarat keluar:** susut stok terpisah dari penjualan; expected cash dapat dicocokkan; struk dan profil toko sesuai transaksi tersimpan.

### Phase 5 — Demo acceptance

- [ ] Jalankan seluruh backend tests: `python -m pytest -q` dari `backend`.
- [ ] Build frontend: `npm run build` dari `frontend`.
- [ ] Jalankan skenario manual pada kamera, nampan campuran, uang tunai, Snap Sandbox, notifikasi duplikat, refund sandbox/manual, dan pemulihan setelah worker gagal.
- [ ] Catat hasil, akurasi model, durasi training, batasan hardware, serta fitur yang masih memakai fallback manual.

**Syarat keluar:** semua fungsi yang diperlihatkan benar-benar bekerja; satu-satunya simulasi eksternal adalah environment Midtrans Sandbox. Kesiapan produksi tetap gate terpisah setelah demo.

## Prasyarat dan Keputusan Terbuka

- Siapkan foto produk nyata dari toko, nama kelas konsisten, label kotak, dan foto nampan campuran; panduan saat ini menargetkan 150 foto per produk sebagai titik awal, bukan jaminan akurasi.
- Ukur apakah worker CPU dalam image Docker saat ini menyelesaikan training dalam durasi yang dapat diterima. Jika tidak, pilih host GPU sebelum menjanjikan training cepat; jangan mengganti training nyata dengan simulasi.
- Pilih kanal Snap Sandbox yang aktif di akun uji. Refund API Midtrans hanya berlaku untuk metode dan transaksi yang memenuhi syarat settlement; kanal lain harus memakai proses manual yang tercatat.
- Tentukan masa berlaku pembayaran dan sesuaikan dengan reservasi stok, tanpa melepas stok sebelum pembayaran dapat diselesaikan.
