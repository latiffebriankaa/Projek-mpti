# Rancangan Roadmap KasirVision

## Tujuan

Menyusun roadmap untuk membuat demo KasirVision berfungsi sungguhan tanpa membangun ulang sistem. Kamera, katalog, pelatihan dan inferensi model, stok, serta transaksi harus benar-benar berjalan; hanya pembayaran Midtrans yang menggunakan Sandbox. Kesiapan transaksi live dan operasional produksi menjadi fase setelah demo.

## Sasaran

- Pertahankan alur katalog, stok, transaksi, laporan, dan pembayaran tunai yang sudah tersedia.
- Untuk tahap penggunaan oleh klien, sediakan satu instalasi dan database terpisah per toko; jangan mencampur data beberapa toko pada satu instalasi.
- Sediakan pengaturan **Menu Hari Ini** untuk mengaktifkan produk yang dijual pada hari/periode tertentu tanpa menghapus katalog atau melatih ulang kelas yang modelnya sudah kenal.
- Sediakan alur admin untuk mendaftarkan produk baru dengan kamera, mengambil contoh gambar satu produk pada satu waktu, dan memberi label lokasi objek untuk dataset.
- Jalankan pelatihan YOLO yang nyata sebagai pekerjaan backend di latar belakang. Uji model kandidat sebelum diaktifkan dan pertahankan kemampuan kembali ke model sebelumnya.
- Jangan mewajibkan pelatihan ulang setiap kali menu berubah. Produk baru tetap dapat dipilih manual sampai data cukup dan model kandidat untuk kelas tersebut lolos evaluasi.
- Pertahankan tujuan pemindaian beberapa produk sekaligus pada nampan di kasir; akurasi harus divalidasi dengan foto nampan berisi campuran produk, bukan hanya foto satu produk.
- Sediakan alur saat deteksi ragu atau produk tidak dikenali: kasir dapat memilih/koreksi secara manual, dan admin dapat meninjau contoh yang dipilih sebagai data kandidat.
- Tampilkan kesiapan data dan kelas, status pekerjaan training, metrik evaluasi, versi model aktif/kandidat, serta hasil aktivasi atau rollback.
- Catat produk rusak/kedaluwarsa sebagai pergerakan stok tersendiri, agar stok fisik dan laporan penjualan tidak tercampur dengan susut barang.
- Sediakan tutup shift kasir dengan pencocokan uang tunai yang diharapkan terhadap hitung kas aktual; sediakan bukti transaksi terperinci yang bisa dicetak atau diunduh.
- Sediakan profil toko sederhana yang dapat diatur admin (nama, alamat/kontak, dan identitas pada struk), bukan hanya nama melalui konfigurasi server.
- Integrasikan Midtrans Snap dalam Sandbox untuk demo, dengan status pembayaran yang dikonfirmasi melalui notifikasi server Midtrans Sandbox.
- Kurangi stok hanya setelah pembayaran tunai dikonfirmasi atau pembayaran Midtrans terverifikasi berhasil. Tangani pembayaran tertunda, gagal, kedaluwarsa, dan notifikasi berulang dengan aman.
- Selama pembayaran Midtrans masih berlaku, tahan stok agar tidak terjual lewat transaksi lain; waktu pelepasan reservasi harus selaras dengan masa berlaku pembayaran.
- Sediakan refund penuh yang dapat dilacak untuk transaksi tunai dan Midtrans Sandbox; status refund tidak boleh disamakan dengan pembatalan order atau pengembalian stok.
- Kembalikan stok jual hanya untuk barang yang benar-benar kembali dan masih layak jual; barang rusak/kedaluwarsa dicatat sebagai susut.
- Tambahkan kesiapan operasional: backup dan uji pemulihan data, pemantauan kegagalan pembayaran/pelatihan, serta kebijakan penyimpanan dan penghapusan foto.

## Bukan sasaran

- Tidak mengubah kode aplikasi dalam pekerjaan perencanaan ini.
- Tidak menganggap nama produk dan video kamera saja cukup untuk melatih YOLO; contoh harus memiliki label objek yang diperlukan.
- Tidak menonaktifkan pembayaran tunai atau memaksa semua transaksi menggunakan Midtrans.
- Tidak menggunakan kredensial atau memproses pembayaran Midtrans Live pada fase demo.
- Tidak merancang multi-tenancy pada satu instalasi untuk tahap awal; setiap toko memiliki lingkungan dan data terpisah.
- Tidak menambahkan fitur yang jauh dari tujuan kasir dan computer vision, seperti loyalty, delivery, atau pemesanan online.
- Tidak mencakup refund parsial pada fase demo; versi awal hanya mendukung refund penuh yang tercatat dan terverifikasi.

## Batasan dan risiko

- Proyek saat ini menyimpan koreksi nama/jumlah, tetapi belum menyimpan kotak objek untuk data YOLO.
- Pelatihan dapat memakan sumber daya server; proses harus berjalan terpisah dari permintaan kasir.
- Integrasi Snap Sandbox bersifat asinkron. Status transaksi, reservasi stok, verifikasi notifikasi, idempotensi, dan kedaluwarsa pembayaran tetap perlu dirancang dan diuji.
- Refund Midtrans memiliki status dan notifikasi tersendiri; klik admin tidak boleh dianggap sebagai bukti dana sudah kembali.
- Refund melalui API Midtrans hanya tersedia untuk metode tertentu (kartu, e-wallet, QRIS, ShopeePay, Akulaku) dan transaksi berstatus settlement dengan dana yang dapat dicairkan; metode lain perlu proses refund manual merchant yang tetap dicatat di aplikasi ([dokumentasi Midtrans](https://docs.midtrans.com/docs/how-can-i-refund-transaction)).
- Model yang baru dilatih dapat menurunkan akurasi; evaluasi dan rollback diperlukan sebelum aktivasi.
- Menu harian yang berubah tidak otomatis menghasilkan data berlabel yang cukup untuk model baru; pengenalan visual dapat tertunda sementara penjualan manual tetap tersedia.
- Instalasi terpisah mengurangi risiko data lintas toko tercampur, tetapi setiap instalasi perlu pembaruan, backup, dan pemantauan yang konsisten.
- Foto nampan dapat memuat informasi yang tidak diperlukan untuk pelatihan; akses dan masa penyimpanannya perlu dibatasi.
- Panduan training proyek saat ini menyarankan 150 foto per produk sebagai target awal; pengambilan dan pelabelan data bisa menjadi pekerjaan besar untuk menu yang berganti setiap hari.

## Pendekatan yang dipertimbangkan

### Computer vision

1. Pemindaian satu produk pada satu waktu saat pendaftaran dan saat kasir: paling sederhana untuk tahap awal, tetapi lebih lambat bagi kasir dan berbeda dari alur nampan saat ini.
2. Pendaftaran contoh satu produk pada satu waktu, dengan tujuan kasir memindai beberapa produk sekaligus setelah model tervalidasi: menjaga pendaftaran tetap mudah sambil mempertahankan pengalaman kasir yang cepat, tetapi membutuhkan data berlabel dari nampan campuran.
3. Mempertahankan pelatihan sepenuhnya di luar aplikasi: perubahan aplikasi paling kecil, tetapi tidak memenuhi kebutuhan pengguna mengelola menu yang berubah melalui aplikasi.

Pilihan rancangan: pendekatan 2. Pendaftaran satu per satu adalah cara mengumpulkan contoh, bukan jaminan bahwa model langsung siap mendeteksi beberapa produk dalam satu nampan.

Rekomendasi pelabelan: kamera mengambil contoh yang bervariasi, lalu petugas menggambar atau mengonfirmasi kotak pada foto-foto terpilih—bukan harus memberi label setiap bingkai video. Sistem tidak boleh menyatakan produk siap dikenali sampai dataset cukup, pelatihan nyata berhasil, dan model lolos pengujian. Dataset uji harus mencakup nampan campuran.

### Pembayaran Midtrans

1. Snap: checkout siap pakai dan integrasi awal lebih sederhana, dengan fleksibilitas tampilan yang lebih terbatas.
2. Core API: kontrol tampilan lebih besar, dengan pekerjaan integrasi dan penanganan pembayaran yang lebih banyak.

Pilihan pengguna: Snap Sandbox untuk fase demo; kredensial Live ditunda ke fase produksi.

### Penggunaan oleh klien

1. Satu aplikasi bersama dengan isolasi data untuk banyak toko: memusatkan operasi, tetapi memerlukan perubahan arsitektur multi-tenant dan pengujian isolasi yang ketat.
2. Satu instalasi dan database per toko: lebih sederhana untuk tahap awal dan menjaga data/model tiap klien terpisah, tetapi perlu proses deployment, backup, dan pembaruan per instalasi.

Pilihan pengguna: pendekatan 2.

## Tahapan yang direncanakan

1. Pastikan demo berjalan pada instalasi terpisah untuk satu toko, dengan kamera dan backend nyata serta konfigurasi Sandbox yang aman.
2. Selesaikan Menu Hari Ini serta pendaftaran produk melalui kamera, termasuk pengambilan/pelabelan foto contoh dan fallback pemilihan produk manual.
3. Implementasikan training YOLO nyata di backend sebagai pekerjaan latar belakang; tampilkan kesiapan dataset/status/versi, validasi model kandidat pada data produk dan nampan campuran, lalu aktifkan/rollback dengan aman.
4. Lengkapi alur deteksi ragu/tidak dikenal agar kasir dapat mengoreksi dan admin dapat meninjau data kandidat.
5. Sesuaikan transaksi untuk status pembayaran tertunda dan reservasi stok; integrasikan Midtrans Snap Sandbox serta notifikasi pembayaran yang diverifikasi dan idempoten.
6. Tambahkan refund penuh tunai dan Midtrans Sandbox dengan status terpisah, idempotensi, alasan, dan perlakuan stok berdasarkan kondisi barang.
7. Uji alur end-to-end: menu hari ini, pendaftaran produk, pelatihan, scan multi-produk, koreksi, stok, tunai, Snap Sandbox, refund, laporan, dan pemulihan dari kegagalan.
8. Lengkapi demo dengan pengaturan profil toko dan alur operasional: catat barang rusak/kedaluwarsa, tutup shift dan rekonsiliasi kas, serta cetak/unduh bukti transaksi terperinci.
9. Setelah demo disetujui, rencanakan fase produksi terpisah: kredensial Live, backup/pemulihan terjadwal, HTTPS, pemantauan, retensi data, rekonsiliasi pembayaran dan pilot operasional.

## Gerbang keberhasilan demo

- Kamera, penyimpanan data, pelatihan, dan inferensi benar-benar aktif; tidak ada progres training atau hasil deteksi palsu yang ditampilkan sebagai nyata.
- Produk baru tetap dapat dijual manual sebelum modelnya siap. Model baru hanya aktif setelah evaluasi; tersedia cara kembali ke model sebelumnya.
- Produk yang sudah dikenal model bisa dimasukkan/dikeluarkan dari Menu Hari Ini tanpa mengubah kelas model; produk yang benar-benar baru mengikuti pengumpulan data dan pelatihan.
- Deteksi ragu/tidak dikenal tidak boleh otomatis menambahkan item atau harga yang keliru ke transaksi.
- Barang rusak/kedaluwarsa tercatat terpisah dari penjualan, dan angka kas saat tutup shift dapat dibandingkan dengan transaksi tunai aplikasi.
- Profil toko tampil konsisten pada aplikasi dan bukti transaksi; struk cocok dengan item, total, dan status pembayaran yang tersimpan.
- Pengujian computer vision mencakup produk dan kondisi kamera yang dituju, termasuk nampan campuran. Target awal proyek mAP@0.5 >= 0.85 dilengkapi uji operasional.
- Midtrans memakai Sandbox, tetapi seluruh siklus status (berhasil, tertunda, gagal, kedaluwarsa, notifikasi duplikat dan retry) berjalan melalui integrasi backend, bukan tombol simulasi.
- Refund penuh Midtrans hanya ditandai selesai setelah provider mengonfirmasinya; refund tunai dan kondisi barang dicatat sebelum stok diperbarui.
- Kegagalan pelatihan atau pembayaran tidak membuat transaksi/penurunan stok palsu dan tidak menghentikan jalur tunai/manual.

## Keputusan yang masih terbuka untuk perencanaan

- Kanal pembayaran Snap Sandbox yang akan ditampilkan dalam demo.
- Refund pada fase demo dibatasi ke refund penuh; refund parsial ditunda.
- Kapasitas komputasi dan lokasi penyimpanan dataset/model untuk setiap toko.
- Kriteria akurasi dan ambang kelulusan model sebelum dapat diaktifkan.
- Masa berlaku pembayaran tertunda dan aturan pelepasan reservasi stok.
- Masa retensi foto deteksi/training dan jadwal backup yang sesuai operasional toko.
