import torch
import torch.nn as nn
from torchvision import models

CUSTOM_MODEL_PREFIX = "custom:"

_MODEL_BUILDERS: dict[str, tuple[callable, int]] = {
    "resnet18": (models.resnet18, 224),
    "resnet50": (models.resnet50, 224),
    "resnet101": (models.resnet101, 224),
    "vgg16": (models.vgg16, 224),
    "densenet121": (models.densenet121, 224),
    "efficientnet_b0": (models.efficientnet_b0, 224),
    "efficientnet_b3": (models.efficientnet_b3, 224),
    "mobilenet_v2": (models.mobilenet_v2, 224),
    "mobilenet_v3_large": (models.mobilenet_v3_large, 224),
    "inception_v3": (models.inception_v3, 299),
}

AVAILABLE_MODELS = list(_MODEL_BUILDERS.keys())


class NormalizedModel(nn.Module):

    def __init__(self, backbone: nn.Module, mean: list[float], std: list[float]):
        super().__init__()
        self.backbone = backbone
        self.register_buffer("mean", torch.tensor(mean).view(1, -1, 1, 1))
        self.register_buffer("std", torch.tensor(std).view(1, -1, 1, 1))

    def forward(self, x):
        return self.backbone((x - self.mean) / self.std)


def input_size_for(model_name: str, backbone: nn.Module | None = None) -> int:
    if model_name in _MODEL_BUILDERS:
        return _MODEL_BUILDERS[model_name][1]
    if isinstance(backbone, models.Inception3):
        return 299
    return 224


def reset_weights(backbone: nn.Module) -> None:
    for name, module in backbone.named_modules():
        if hasattr(module, "reset_parameters"):
            module.reset_parameters()
        elif any(True for _ in module.parameters(recurse=False)):
            raise ValueError(
                f"Nie można zresetować wag warstwy {name} ({type(module).__name__}) - "
                "pełne uczenie nie jest dostępne dla tego modelu. Wybierz fine-tuning."
            )


def load_model(
    model_name: str,
    device: torch.device,
    mean: list[float],
    std: list[float],
    custom_model_path: str = None,
    pretrained: bool = True,
) -> NormalizedModel:
    if model_name.startswith(CUSTOM_MODEL_PREFIX):
        if not custom_model_path:
            raise ValueError(f"Brak ścieżki do pliku modelu niestandardowego: {model_name}")

        print(f"[MODEL] Ładuję model niestandardowy: {custom_model_path}")
        backbone = torch.load(custom_model_path, map_location=device, weights_only=False)
        if not isinstance(backbone, nn.Module):
            raise ValueError(
                f"Plik {custom_model_path} nie zawiera zserializowanego modelu PyTorch (nn.Module)."
            )
        if not pretrained:
            reset_weights(backbone)
    elif model_name in _MODEL_BUILDERS:
        print(f"[MODEL] Ładuję model: {model_name}")
        builder, _ = _MODEL_BUILDERS[model_name]
        backbone = builder(weights="DEFAULT" if pretrained else None)
    else:
        raise ValueError(f"Nieznany model: {model_name}. Dostępne: {AVAILABLE_MODELS}")

    model = NormalizedModel(backbone, mean, std).to(device)
    model.eval()
    return model


def freeze_batch_norm(model: nn.Module) -> None:
    for module in model.modules():
        if isinstance(module, nn.modules.batchnorm._BatchNorm):
            module.eval()


def prepare_for_training(model: NormalizedModel, num_classes: int, device: torch.device) -> None:
    linear_layers = [(name, m) for name, m in model.backbone.named_modules() if isinstance(m, nn.Linear)]
    if not linear_layers:
        raise ValueError("Nie znaleziono warstwy klasyfikującej (nn.Linear) w modelu bazowym.")

    name, layer = linear_layers[-1]
    if layer.out_features == num_classes:
        return

    *path, attr = name.split(".")
    parent = model.backbone
    for part in path:
        parent = getattr(parent, part)
    setattr(parent, attr, nn.Linear(layer.in_features, num_classes).to(device))


def count_layers(model: NormalizedModel) -> int:
    return sum(isinstance(m, (nn.Conv2d, nn.Linear)) for m in model.backbone.modules())


def freeze_initial_layers(model: NormalizedModel, num_layers: int) -> list[nn.Module]:
    total = count_layers(model)
    if num_layers >= total:
        raise ValueError(
            f"Nie można zamrozić {num_layers} warstw - model ma {total}, a ostatnia (klasyfikator) musi się uczyć."
        )

    for param in model.parameters():
        param.requires_grad_(True)

    frozen_batch_norms = []
    seen_layers = 0
    for module in model.backbone.modules():
        if any(True for _ in module.children()):
            continue
        if isinstance(module, (nn.Conv2d, nn.Linear)):
            seen_layers += 1
        if not 0 < seen_layers <= num_layers:
            continue
        for param in module.parameters(recurse=False):
            param.requires_grad_(False)
        if isinstance(module, nn.modules.batchnorm._BatchNorm):
            frozen_batch_norms.append(module)
    return frozen_batch_norms

