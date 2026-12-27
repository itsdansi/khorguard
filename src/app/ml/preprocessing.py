import torch
import torchvision.transforms.functional as F
from PIL import Image


def preprocess(image: Image.Image, image_size: int) -> torch.Tensor:
    """Resize and normalize a PIL image to a (3, H, W) float tensor."""
    resized = F.resize(image, [image_size, image_size])
    tensor = F.to_tensor(resized)
    return F.normalize(
        tensor,
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225],
    )
