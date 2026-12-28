from huggingface_hub import hf_hub_download

# Define each Hugging Face details
repo_id = "IceKhoffi/chicken-object-detection-yolov11s"
filename = "yolov11s.pt"
model_path = hf_hub_download(
    repo_id="IceKhoffi/chicken-object-detection-yolov11s",
    filename="yolov11s.pt",
    local_dir="models",
)
