"""Train custom YOLO fire/smoke weights on a prepared D-Fire YOLO dataset."""
import argparse
from pathlib import Path
from ultralytics import YOLO

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", required=True)
    p.add_argument("--epochs", type=int, default=50)
    p.add_argument("--device", default="0")
    p.add_argument("--batch", type=int, default=16)
    args = p.parse_args()
    model = YOLO("yolov8n.pt")
    model.train(data=str(Path(args.data).resolve()), epochs=args.epochs, imgsz=640,
                batch=args.batch, device=args.device, seed=42,
                project="runs/smartfire", name="dfire", exist_ok=False)
    best = Path(model.trainer.best)
    trained = YOLO(str(best))
    metrics = trained.val(data=str(Path(args.data).resolve()), split="test", imgsz=640, device=args.device)
    print("Best weights:", best)
    print("Test mAP50:", metrics.box.map50, "mAP50-95:", metrics.box.map)
    print("Test class mAP50-95:", metrics.box.maps)

if __name__ == "__main__":
    main()
