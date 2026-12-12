import torch
import torch.nn as nn
import pytest

from attacks import ATTACKS, GRADIENT_FREE_ATTACKS, resolve_attack_params, run_attack
from attacks.black_box import simba_attack, square_attack
from attacks.carlini_wagner import carlini_wagner_attack
from attacks.deepfool import deepfool_attack
from attacks.gradient_based import bim_attack, pgd_attack


class LinearProbe(nn.Module):

    def __init__(self, num_classes: int = 2):
        super().__init__()
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.fc = nn.Linear(3, num_classes)

    def forward(self, x):
        return self.fc(self.pool(x).flatten(1))


@pytest.fixture
def probe_model():
    return LinearProbe()


def test_run_attack_raises_for_unknown_attack_type(probe_model):
    images = torch.rand(1, 3, 4, 4)
    labels = torch.tensor([0])
    with pytest.raises(ValueError):
        run_attack(probe_model, images, labels, "NOT_A_REAL_ATTACK", "cpu")


def test_all_registered_attacks_stay_within_unit_range(probe_model):
    images = torch.rand(1, 3, 4, 4)
    labels = torch.tensor([0])

    for attack_type in ATTACKS:
        perturbed = run_attack(probe_model, images, labels, attack_type, "cpu")
        assert perturbed.shape == images.shape
        assert perturbed.min() >= -1e-5
        assert perturbed.max() <= 1.0 + 1e-5


def test_fgsm_perturbation_is_bounded_by_epsilon(probe_model):
    images = torch.rand(1, 3, 4, 4)
    labels = torch.tensor([0])
    epsilon = ATTACKS["FGSM"]["params"]["epsilon"]

    perturbed = run_attack(probe_model, images, labels, "FGSM", "cpu")

    assert (perturbed - images).abs().max() <= epsilon + 1e-5


def test_fgsm_uses_overridden_epsilon(probe_model):
    images = _mid_range_images()
    labels = torch.tensor([0])

    perturbed = run_attack(probe_model, images, labels, "FGSM", "cpu", {"epsilon": 0.01})

    assert (perturbed - images).abs().max() <= 0.01 + 1e-5


def test_resolve_attack_params_merges_overrides_with_defaults():
    params = resolve_attack_params("PGD", {"epsilon": 0.05, "num_iter": 3.0})

    assert params == {"epsilon": 0.05, "alpha": ATTACKS["PGD"]["params"]["alpha"], "num_iter": 3}
    assert isinstance(params["num_iter"], int)


def test_resolve_attack_params_rejects_unknown_param():
    with pytest.raises(ValueError):
        resolve_attack_params("FGSM", {"alpha": 0.1})


def test_gradient_free_attacks_return_detached_output(probe_model):
    images = torch.rand(1, 3, 4, 4)
    labels = torch.tensor([0])

    for attack_type in GRADIENT_FREE_ATTACKS:
        perturbed = run_attack(probe_model, images, labels, attack_type, "cpu")
        assert not perturbed.requires_grad


def _mid_range_images():
    torch.manual_seed(0)
    return torch.rand(1, 3, 4, 4) * 0.5 + 0.25


@pytest.mark.parametrize("attack_type", ["PGD", "BIM", "MIM", "SIMBA", "SQUARE"])
def test_iterative_attacks_are_projected_onto_epsilon_ball(probe_model, attack_type):
    images = _mid_range_images()
    epsilon = ATTACKS[attack_type]["params"]["epsilon"]

    perturbed = run_attack(probe_model, images, torch.tensor([0]), attack_type, "cpu")

    assert (perturbed - images).abs().max() <= epsilon + 1e-5


@pytest.mark.parametrize("attack_type", ["FGSM", "PGD", "BIM", "MIM"])
def test_gradient_attacks_increase_classification_loss(probe_model, attack_type):
    images = _mid_range_images()
    labels = torch.tensor([0])

    perturbed = run_attack(probe_model, images, labels, attack_type, "cpu")

    with torch.no_grad():
        loss_before = nn.functional.cross_entropy(probe_model(images), labels)
        loss_after = nn.functional.cross_entropy(probe_model(perturbed), labels)
    assert loss_after > loss_before


@pytest.mark.parametrize("attack_type", list(ATTACKS))
def test_attacks_do_not_modify_input_tensor_in_place(probe_model, attack_type):
    images = _mid_range_images()
    original = images.clone()

    run_attack(probe_model, images, torch.tensor([0]), attack_type, "cpu")

    assert torch.equal(images, original)


def test_pgd_starts_from_random_point_unlike_bim(probe_model):
    images = _mid_range_images()
    params = {"epsilon": 0.1, "alpha": 0.01, "num_iter": 1}

    torch.manual_seed(1)
    pgd = pgd_attack(probe_model, images, torch.tensor([0]), **params)
    bim = bim_attack(probe_model, images, torch.tensor([0]), **params)

    assert not torch.allclose(pgd, bim)


def test_carlini_wagner_returns_original_when_attack_fails(probe_model):
    images = _mid_range_images()
    labels = torch.tensor([0])

    perturbed = carlini_wagner_attack(probe_model, images, labels, max_iter=1, learning_rate=0.0001)

    with torch.no_grad():
        fooled = probe_model(perturbed).argmax(dim=1).item() != labels.item()
    assert fooled or torch.equal(perturbed, images)


@pytest.mark.parametrize("attack", [simba_attack, square_attack])
def test_black_box_attacks_keep_fooling_once_successful(attack):
    model = LinearProbe()
    with torch.no_grad():
        model.fc.weight.copy_(torch.tensor([[10.0, 0.0, 0.0], [0.0, 10.0, 0.0]]))
        model.fc.bias.zero_()
    images = torch.full((1, 3, 4, 4), 0.5)
    images[:, 1] = 0.49
    labels = torch.tensor([0])

    torch.manual_seed(0)
    perturbed = attack(model, images, labels, epsilon=0.05)

    with torch.no_grad():
        assert model(perturbed).argmax(dim=1).item() != 0


def _two_class_model():
    model = LinearProbe()
    with torch.no_grad():
        model.fc.weight.copy_(torch.tensor([[10.0, 0.0, 0.0], [0.0, 10.0, 0.0]]))
        model.fc.bias.zero_()
    return model


@pytest.mark.parametrize("confidence", [0.0, 0.5, 2.0])
def test_carlini_wagner_result_meets_requested_confidence(confidence):
    model = _two_class_model()
    images = torch.full((1, 3, 4, 4), 0.5)
    images[:, 1] = 0.45
    labels = torch.tensor([0])

    perturbed = carlini_wagner_attack(model, images, labels, c=10.0, learning_rate=0.05, max_iter=200, confidence=confidence)

    with torch.no_grad():
        logits = model(perturbed)[0]
    margin = (logits[1] - logits[0]).item()
    assert torch.equal(perturbed, images) or margin > confidence


def test_carlini_wagner_higher_confidence_gives_larger_margin():
    model = _two_class_model()
    images = torch.full((1, 3, 4, 4), 0.5)
    images[:, 1] = 0.45
    labels = torch.tensor([0])

    margins = []
    for confidence in (0.0, 2.0):
        perturbed = carlini_wagner_attack(model, images, labels, c=10.0, learning_rate=0.05, max_iter=200, confidence=confidence)
        with torch.no_grad():
            logits = model(perturbed)[0]
        margins.append((logits[1] - logits[0]).item())
    assert margins[1] > 2.0 > margins[0] > 0


def test_deepfool_leaves_already_misclassified_images_unchanged():
    model = _two_class_model()
    images = torch.full((1, 3, 4, 4), 0.5)
    images[:, 1] = 0.6
    wrong_label = torch.tensor([0])

    perturbed = deepfool_attack(model, images, wrong_label)

    assert torch.equal(perturbed, images)


def test_deepfool_fools_correctly_classified_images():
    model = _two_class_model()
    images = torch.full((1, 3, 4, 4), 0.5)
    images[:, 1] = 0.45
    labels = torch.tensor([0])

    perturbed = deepfool_attack(model, images, labels)

    with torch.no_grad():
        assert model(perturbed).argmax(dim=1).item() != 0
