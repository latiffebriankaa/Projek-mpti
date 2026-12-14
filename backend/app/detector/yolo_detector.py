"""Detektor YOLO (Ultralytics). Model dimuat sekali lalu dipakai ulang."""
from io import BytesIO
from threading import RLock

from PIL import Image

from .. import config

MODEL_LOCK = RLock()


class DetektorYolo:
    mode = "yolo"
    _inst = None

    def __init__(self):
        self.reload()

    def reload(self):
        if not config.MODEL_PATH.exists():
            raise RuntimeError(
                f"Berkas model tidak ditemukan di {config.MODEL_PATH}. "
                "Latih model dengan folder training/ lalu letakkan best.pt di folder models/, "
                "atau ubah KV_DETEKSI_MODE=simulasi."
            )
        try:
            from ultralytics import YOLO
        except ImportError as e:
            raise RuntimeError(
                "Pustaka ultralytics belum terpasang. Jalankan: pip install ultralytics"
            ) from e
        model = YOLO(str(config.MODEL_PATH))
        self.model = model
        self._model_mtime = config.MODEL_PATH.stat().st_mtime_ns

    @classmethod
    def instance(cls):
        with MODEL_LOCK:
            if cls._inst is None:
                cls._inst = cls()
            return cls._inst

    def deteksi(self, data: bytes, kelas: list[str]):
        with MODEL_LOCK:
            current_mtime = config.MODEL_PATH.stat().st_mtime_ns
            if current_mtime != self._model_mtime:
                try:
                    self.reload()
                except Exception as e:
                    raise RuntimeError("Model aktif baru gagal dimuat") from e
            try:
                gambar = Image.open(BytesIO(data)).convert("RGB")
            except Exception as e:
                raise ValueError("File bukan gambar yang valid") from e
            hasil = self.model.predict(gambar, imgsz=640, conf=0.25, verbose=False)[0]
            nama = hasil.names
            keluaran = []
            for b in hasil.boxes:
                x1, y1, x2, y2 = [round(float(v)) for v in b.xyxy[0].tolist()]
                keluaran.append({
                    "kelas": nama[int(b.cls[0])],
                    "keyakinan": round(float(b.conf[0]), 2),
                    "kotak": [x1, y1, x2, y2],
                })
            return keluaran, gambar.size


def reload_active_model():
    with MODEL_LOCK:
        if DetektorYolo._inst is not None:
            DetektorYolo._inst.reload()
