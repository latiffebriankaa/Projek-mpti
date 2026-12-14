"""Detektor simulasi: menghasilkan kotak contoh tanpa model.

Hasilnya ditentukan oleh isi gambar (hash), sehingga foto yang sama selalu
memberi hasil yang sama. Dipakai untuk pengembangan dan demo sistem sebelum
model YOLO selesai dilatih.
"""
import hashlib
import random
from io import BytesIO

from PIL import Image


class DetektorSimulasi:
    mode = "simulasi"

    def deteksi(self, data: bytes, kelas: list[str]) -> tuple[list[dict], tuple[int, int]]:
        try:
            gambar = Image.open(BytesIO(data))
            gambar.load()
        except Exception as e:
            raise ValueError("File bukan gambar yang valid") from e
        lebar, tinggi = gambar.size
        if not kelas:
            return [], (lebar, tinggi)
        rng = random.Random(hashlib.sha256(data).hexdigest())
        jumlah = rng.randint(2, min(6, max(2, len(kelas) * 2)))
        sel = [(r, c) for r in range(3) for c in range(3)]
        rng.shuffle(sel)
        hasil = []
        for r, c in sel[:jumlah]:
            w, h = lebar / 3, tinggi / 3
            x1, y1 = c * w + w * 0.1, r * h + h * 0.1
            hasil.append({
                "kelas": rng.choice(kelas),
                "keyakinan": round(rng.uniform(0.55, 0.98), 2),
                "kotak": [round(x1), round(y1), round(x1 + w * 0.8), round(y1 + h * 0.8)],
            })
        return hasil, (lebar, tinggi)
