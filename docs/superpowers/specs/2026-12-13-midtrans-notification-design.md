# Desain Notifikasi dan Rekonsiliasi Midtrans

## Tujuan

Menyelesaikan alur pembayaran Snap agar backend hanya menyelesaikan transaksi setelah pembayaran terverifikasi, sambil mempertahankan reservasi stok selama status Midtrans belum pasti.

## Tujuan dan batasan

- Validasi notifikasi publik menggunakan signature Midtrans, lalu cocokkan `order_id` dan `gross_amount` dengan pembayaran tersimpan.
- Sediakan status pembayaran terautentikasi hanya untuk kasir pemilik transaksi atau admin.
- Terapkan perubahan status secara idempoten dan aman terhadap notifikasi duplikat/terlambat: sukses terverifikasi mengurangi stok sekali; gagal/kedaluwarsa terverifikasi melepas reservasi.
- Untuk permintaan status dan saat transaksi baru dimulai, rekonsiliasi pembayaran yang kedaluwarsa atau sesi checkout yang hasilnya belum pasti dengan status API Midtrans.
- Jika status provider gagal diperoleh, order ID/jumlah tidak cocok, atau status masih pending, jangan mengubah status maupun melepas reservasi.
- Jangan mempercayai redirect browser sebagai bukti pembayaran. Tidak menambahkan scheduler periodik atau migrasi database pada tahap ini kecuali implementasi membuktikan diperlukan.

## Pendekatan

- **Rekonsiliasi on-demand (dipilih):** lakukan verifikasi saat endpoint status dipanggil dan sebelum transaksi baru memeriksa ketersediaan stok, terbatas pada pembayaran yang perlu diverifikasi. Paling kecil dan cocok dengan arsitektur sekarang; hold yang kedaluwarsa dapat bertahan sampai ada permintaan berikutnya.
- **Worker periodik:** otomatis memeriksa pembayaran pending. Lebih cepat membersihkan hold yang terminal, tetapi menambah pengelolaan proses, interval, dan operasi yang tidak diperlukan untuk checkpoint ini.

## Rancangan

- Tambahkan router pembayaran dengan `POST /api/pembayaran/midtrans/notifikasi` dan `GET /api/pembayaran/{transaksi_id}/status`.
- Validasi signature dengan rumus resmi Midtrans `SHA512(order_id + status_code + gross_amount + ServerKey)` menggunakan nilai mentah payload dan perbandingan waktu-konstan.
- Notifikasi `settlement`/`capture` baru boleh mengurangi stok setelah status provider dikonfirmasi lewat API status; `transaction_status` dan `fraud_status` tidak tercakup signature, sehingga field tersebut tidak boleh dipercaya sebagai bukti tunggal. Status sukses yang dikonfirmasi mensyaratkan kode `200` dan fraud absent/`accept`; bila hasil provider belum sukses, pembayaran/hold tetap pending.
- Gunakan adapter provider yang sama untuk status notifikasi dan status query. Status hasil query juga harus cocok dengan `order_id` dan jumlah pembayaran tersimpan.
- Verifikasi provider di luar transaksi/row lock database; kemudian gunakan transisi terkunci dan idempoten untuk mengubah pembayaran, transaksi, stok, dan reservasi secara atomik.
- Status API hanya mengembalikan informasi pembayaran yang diperlukan UI. Kesalahan provider mempertahankan status pending dan stok tertahan, serta tidak membocorkan kredensial atau detail respons provider.
- Jika status tidak dapat diverifikasi, endpoint status/notifikasi menjawab 503 agar bisa dicoba lagi; rekonsiliasi sebelum transaksi baru mencatat kegagalan dan tetap melanjutkan pemeriksaan stok dengan hold masih berlaku.
- Daftarkan router baru dan tambah tes untuk signature, otorisasi pemilik, pencocokan order/jumlah, settlement sekali, notifikasi duplikat/terlambat, serta pelepasan hold yang terverifikasi.

## Keputusan implementasi tersisa

Pertahankan struktur FastAPI, SQLAlchemy, dan adapter yang sudah ada. Perluas `ProviderStatus` dengan metadata order/jumlah bila dibutuhkan untuk memverifikasi status query; jangan menambah tabel atau dependency tanpa kebutuhan yang terbukti.
