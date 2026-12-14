"""Mengevaluasi model pada data uji dan mencetak mAP, presisi, recall, serta mAP per kelas.

    python evaluate.py --model ../models/best.pt --data data.yaml
Target PRD: mAP@0.5 >= 0.85.
"""
import argparse

from ultralytics import YOLO


def evaluate_model(model, data, imgsz=640):
    metrics = YOLO(model).val(data=data, split="test", imgsz=imgsz)
    return {
        "map50": float(metrics.box.map50),
        "map": float(metrics.box.map),
        "precision": float(metrics.box.mp),
        "recall": float(metrics.box.mr),
        "names": metrics.names,
    }


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model", default="../models/best.pt")
    a.add_argument("--data", default="data.yaml")
    a = a.parse_args()
    m = YOLO(a.model).val(data=a.data, split="test", imgsz=640)
    print(f"\nmAP@0.5     : {m.box.map50:.3f}")
    print(f"mAP@0.5:0.95: {m.box.map:.3f}")
    print(f"Presisi     : {m.box.mp:.3f}")
    print(f"Recall      : {m.box.mr:.3f}")
    print("\nmAP@0.5 per kelas:")
    for i, nama in m.names.items():
        print(f"  {nama:<20} {m.box.ap50[i]:.3f}" if i < len(m.box.ap50) else "")
    print("\nTarget >= 0.85:", "TERCAPAI" if m.box.map50 >= 0.85 else "BELUM tercapai (tambah data/epoch)")


if __name__ == "__main__":
    main()
