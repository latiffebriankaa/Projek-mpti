"""Pemilihan detektor produk: simulasi (tanpa model) atau YOLO."""
from .. import config


def ambil_detektor():
    if config.DETEKSI_MODE == "yolo":
        from .yolo_detector import DetektorYolo
        return DetektorYolo.instance()
    from .simulasi import DetektorSimulasi
    return DetektorSimulasi()
