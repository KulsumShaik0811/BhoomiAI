"""CNN model definition shared by training and inference. torch is imported lazily so the
rest of the package (and the API) works on machines without it."""

from __future__ import annotations

IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)
ARCHS = ("efficientnet_b0", "resnet50", "resnet18", "convnext_tiny", "efficientnet_v2_s", "mobilenet_v3_large")


def build_cnn(arch: str, n_classes: int, pretrained: bool = False):
    import torch.nn as nn
    from torchvision import models

    if arch == "efficientnet_b0":
        w = models.EfficientNet_B0_Weights.DEFAULT if pretrained else None
        m = models.efficientnet_b0(weights=w)
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, n_classes)
        head = m.classifier
    elif arch == "resnet50":
        w = models.ResNet50_Weights.DEFAULT if pretrained else None
        m = models.resnet50(weights=w)
        m.fc = nn.Linear(m.fc.in_features, n_classes)
        head = m.fc
    elif arch == "resnet18":
        w = models.ResNet18_Weights.DEFAULT if pretrained else None
        m = models.resnet18(weights=w)
        m.fc = nn.Linear(m.fc.in_features, n_classes)
        head = m.fc
    elif arch == "convnext_tiny":
        w = models.ConvNeXt_Tiny_Weights.DEFAULT if pretrained else None
        m = models.convnext_tiny(weights=w)
        m.classifier[2] = nn.Linear(m.classifier[2].in_features, n_classes)
        head = m.classifier
    elif arch == "efficientnet_v2_s":
        w = models.EfficientNet_V2_S_Weights.DEFAULT if pretrained else None
        m = models.efficientnet_v2_s(weights=w)
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, n_classes)
        head = m.classifier
    elif arch == "mobilenet_v3_large":
        w = models.MobileNet_V3_Large_Weights.DEFAULT if pretrained else None
        m = models.mobilenet_v3_large(weights=w)
        m.classifier[3] = nn.Linear(m.classifier[3].in_features, n_classes)
        head = m.classifier
    else:
        raise ValueError(f"Unknown architecture {arch!r}; choose one of {ARCHS}")
    return m, head


def preprocess_pil(pil_image, size: int = 224):
    """PIL RGB image -> normalised tensor [1, 3, size, size]. Same steps as the eval transform."""
    import numpy as np
    import torch

    from PIL import Image

    img = pil_image.convert("RGB").resize((size, size), Image.BILINEAR)  # same as torchvision Resize
    arr = np.asarray(img, dtype=np.float32) / 255.0
    arr = (arr - np.array(IMAGENET_MEAN, dtype=np.float32)) / np.array(IMAGENET_STD, dtype=np.float32)
    return torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)
