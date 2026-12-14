# Panduan Dataset

1. **Tentukan 8-15 produk** dan nama kelasnya (huruf kecil, tanpa spasi, mis. `roti_keju`).
2. **Ambil foto** nampan dengan kamera yang sama dengan saat demo: latar polos, pencahayaan cukup.
   Targetkan minimal 150 foto per produk, campur foto satu jenis dan campuran banyak jenis; variasikan
   posisi, jumlah, sudut, dan cahaya. Sisihkan juga foto dari menu Kasir yang ditandai untuk pelatihan.
3. **Beri label kotak** dengan Roboflow, CVAT, atau LabelImg (format YOLO).
4. **Bagi data** 70% train / 20% val / 10% test, per *foto* (jangan satu nampan terpecah ke dua bagian).
   Susun: `dataset/images/{train,val,test}` dan `dataset/labels/{train,val,test}`.
5. Samakan `names` di `data.yaml` dengan kolom "Nama kelas" di menu Produk.
6. Latih (`train.py`), evaluasi (`evaluate.py`), salin `best.pt` ke `models/`, lalu jalankan sistem dengan
   `KV_DETEKSI_MODE=yolo`.
