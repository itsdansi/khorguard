from ultralytics import YOLO

model = YOLO("yolo26s.pt")  # load a pretrained YOLO26n model
# results = model("https://ultralytics.com/images/bus.jpg")  # run inference
