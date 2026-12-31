from pathlib import Path

from ultralytics import YOLO

# The "-seg" weights return masks; plain "yolo26s.pt" only returns boxes.
model_path = Path("models/yolo26s-seg.pt")
model_path.parent.mkdir(exist_ok=True)
model = YOLO(str(model_path))  # downloads the pretrained weights if missing
