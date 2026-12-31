"""The two droppings classifiers: our own CNN and a fine-tuned MobileNetV2."""

from torch import nn
from torchvision.models import MobileNet_V2_Weights, mobilenet_v2


class SmallCNN(nn.Sequential):
    """Baseline trained from scratch: five conv blocks, then one linear layer."""

    def __init__(self, num_classes: int) -> None:
        layers: list[nn.Module] = []
        channels = 3
        for width in (32, 64, 128, 256, 256):
            layers += [
                nn.Conv2d(channels, width, 3, padding=1, bias=False),
                nn.BatchNorm2d(width),
                nn.ReLU(),
                nn.MaxPool2d(2),
            ]
            channels = width
        layers += [
            nn.AdaptiveAvgPool2d(1),
            nn.Flatten(),
            nn.Dropout(0.3),
            nn.Linear(channels, num_classes),
        ]
        super().__init__(*layers)


def build_model(name: str, num_classes: int, pretrained: bool = True) -> nn.Module:
    """Set pretrained=False when saved weights will be loaded straight after."""
    if name == "cnn":
        return SmallCNN(num_classes)
    if name == "mobilenet":
        model = mobilenet_v2(weights=MobileNet_V2_Weights.IMAGENET1K_V2 if pretrained else None)
        model.classifier = nn.Sequential(
            nn.Dropout(0.3), nn.Linear(model.last_channel, num_classes)
        )
        return model
    raise ValueError(f"Unknown model: {name}")
