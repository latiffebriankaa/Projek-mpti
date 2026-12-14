"""Melatih model YOLO untuk KasirVision (transfer learning).

Jalankan di Google Colab / Kaggle (GPU):
    pip install ultralytics
    python train.py --data data.yaml --model yolov8n.pt --epochs 80
Hasil terbaik: runs/kasirvision/weights/best.pt -> salin ke folder models/ pada proyek.
"""
import argparse

from ultralytics import YOLO


def train_model(data, model="yolov8n.pt", epochs=80, imgsz=640, batch=16, name="kasirvision"):
    return YOLO(model).train(data=data, epochs=epochs, imgsz=imgsz, batch=batch,
                             project="runs", name=name, patience=20, exist_ok=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--data", default="data.yaml")
    a.add_argument("--model", default="yolov8s.pt", help="yolov8n.pt (ringan) atau yolov8s.pt (lebih akurat)")
    a.add_argument("--epochs", type=int, default=80)
    a.add_argument("--imgsz", type=int, default=640)
    a.add_argument("--batch", type=int, default=16)
    a.add_argument("--name", default="kasirvision")
    a = a.parse_args()
    YOLO(a.model).train(data=a.data, epochs=a.epochs, imgsz=a.imgsz, batch=a.batch,
                        project="runs", name=a.name, patience=20, exist_ok=True)


if __name__ == "__main__":
    main()
