import pytest
import torch
import torch.nn as nn

from models import model_loader
from models.model_loader import (
    CUSTOM_MODEL_PREFIX,
    NormalizedModel,
    freeze_batch_norm,
    load_model,
    prepare_for_training,
    reset_weights,
)


def test_freeze_batch_norm_allows_single_sample_training_step():
    backbone = nn.Sequential(nn.Flatten(), nn.Linear(12, 4), nn.BatchNorm1d(4), nn.Linear(4, 2))
    model = NormalizedModel(backbone, mean=[0.5] * 3, std=[0.5] * 3)
    model.train()
    freeze_batch_norm(model)

    loss = nn.CrossEntropyLoss()(model(torch.rand(1, 3, 2, 2)), torch.tensor([0]))
    loss.backward()

    assert not backbone[2].training
    assert backbone[1].training


def test_normalized_model_applies_mean_std():
    model = NormalizedModel(nn.Identity(), mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])

    x = torch.zeros(1, 3, 2, 2)
    output = model(x)

    assert torch.allclose(output, torch.full_like(x, -1.0))


def test_prepare_for_training_resizes_final_linear_layer(tiny_model, device):
    prepare_for_training(tiny_model, num_classes=5, device=device)

    assert tiny_model.backbone.fc.out_features == 5
    assert tiny_model.backbone.fc.in_features == 3


def test_prepare_for_training_is_noop_when_size_already_matches(tiny_model, device):
    original_layer = tiny_model.backbone.fc
    prepare_for_training(tiny_model, num_classes=2, device=device)

    assert tiny_model.backbone.fc is original_layer


def test_prepare_for_training_raises_without_linear_layer(device):
    class NoLinear(nn.Module):
        def forward(self, x):
            return x

    model = NormalizedModel(NoLinear(), mean=[0.5] * 3, std=[0.5] * 3)
    with pytest.raises(ValueError):
        prepare_for_training(model, num_classes=3, device=device)


def test_load_model_custom_path_loads_saved_backbone(tmp_path, device):
    backbone = nn.Linear(3, 2)
    model_path = tmp_path / "model.pt"
    torch.save(backbone, model_path)

    model = load_model(f"{CUSTOM_MODEL_PREFIX}abc", device, [0.5] * 3, [0.5] * 3, custom_model_path=str(model_path))

    assert isinstance(model, NormalizedModel)
    assert isinstance(model.backbone, nn.Linear)


def test_load_model_custom_without_path_raises(device):
    with pytest.raises(ValueError):
        load_model(f"{CUSTOM_MODEL_PREFIX}abc", device, [0.5] * 3, [0.5] * 3, custom_model_path=None)


def test_load_model_unknown_name_raises(device):
    with pytest.raises(ValueError):
        load_model("not-a-real-model", device, [0.5] * 3, [0.5] * 3)


def test_load_model_custom_file_without_module_raises(tmp_path, device):
    model_path = tmp_path / "not_a_model.pt"
    torch.save({"just": "a dict"}, model_path)

    with pytest.raises(ValueError):
        load_model(f"{CUSTOM_MODEL_PREFIX}abc", device, [0.5] * 3, [0.5] * 3, custom_model_path=str(model_path))


def test_freeze_initial_layers_freezes_layer_with_its_batch_norm(tiny_model):
    from models.model_loader import count_layers, freeze_initial_layers

    frozen_batch_norms = freeze_initial_layers(tiny_model, 1)

    assert count_layers(tiny_model) == 2
    assert not tiny_model.backbone.conv.weight.requires_grad
    assert not tiny_model.backbone.bn.weight.requires_grad
    assert tiny_model.backbone.fc.weight.requires_grad
    assert frozen_batch_norms == [tiny_model.backbone.bn]


def test_freeze_initial_layers_zero_unfreezes_previously_frozen_model(tiny_model):
    from models.model_loader import freeze_initial_layers

    for param in tiny_model.parameters():
        param.requires_grad_(False)

    assert freeze_initial_layers(tiny_model, 0) == []
    assert all(param.requires_grad for param in tiny_model.parameters())


def test_load_model_builtin_without_pretrained_uses_random_weights(device, monkeypatch):
    calls = []
    monkeypatch.setitem(
        model_loader._MODEL_BUILDERS, "resnet18",
        (lambda weights: calls.append(weights) or nn.Linear(3, 2), 224),
    )

    load_model("resnet18", device, [0.5] * 3, [0.5] * 3)
    load_model("resnet18", device, [0.5] * 3, [0.5] * 3, pretrained=False)

    assert calls == ["DEFAULT", None]


def test_load_model_custom_without_pretrained_resets_weights(tmp_path, device):
    backbone = nn.Sequential(nn.Conv2d(3, 3, 1), nn.BatchNorm2d(3), nn.Linear(3, 2))
    nn.init.constant_(backbone[0].weight, 7.0)
    backbone[1].running_mean.fill_(5.0)
    model_path = tmp_path / "model.pt"
    torch.save(backbone, model_path)

    kept = load_model(f"{CUSTOM_MODEL_PREFIX}abc", device, [0.5] * 3, [0.5] * 3, str(model_path))
    reset = load_model(f"{CUSTOM_MODEL_PREFIX}abc", device, [0.5] * 3, [0.5] * 3, str(model_path), pretrained=False)

    assert torch.all(kept.backbone[0].weight == 7.0)
    assert not torch.any(reset.backbone[0].weight == 7.0)
    assert torch.all(reset.backbone[1].running_mean == 0)


def test_reset_weights_rejects_layer_that_cannot_be_reset():
    class CustomLayer(nn.Module):
        def __init__(self):
            super().__init__()
            self.scale = nn.Parameter(torch.ones(1))

    with pytest.raises(ValueError, match="CustomLayer"):
        reset_weights(nn.Sequential(nn.Linear(3, 2), CustomLayer()))


def test_input_size_for_catalog_models():
    assert model_loader.input_size_for("inception_v3") == 299
    assert model_loader.input_size_for("resnet18") == 224


def test_input_size_for_custom_inception_uses_architecture():
    from torchvision import models

    backbone = models.Inception3(num_classes=10, aux_logits=False, init_weights=False)
    assert model_loader.input_size_for("custom:trained_x", backbone) == 299


def test_input_size_for_custom_other_model_defaults_to_224(tiny_model):
    assert model_loader.input_size_for("custom:trained_x", tiny_model.backbone) == 224
