import torch

from attacks.black_box import simba_attack, square_attack
from attacks.carlini_wagner import carlini_wagner_attack
from attacks.deepfool import deepfool_attack
from attacks.gradient_based import bim_attack, fgsm_attack, mim_attack, pgd_attack

GRADIENT_FREE_ATTACKS = {"SIMBA", "SQUARE"}

ATTACKS = {
    "FGSM": {
        "name": "Fast Gradient Sign Method",
        "func": fgsm_attack,
        "params": {"epsilon": 0.1},
    },
    "PGD": {
        "name": "Projected Gradient Descent",
        "func": pgd_attack,
        "params": {"epsilon": 0.1, "alpha": 0.01, "num_iter": 20},
    },
    "CARLINI_WAGNER": {
        "name": "Carlini & Wagner",
        "func": carlini_wagner_attack,
        "params": {"c": 1.0, "learning_rate": 0.01, "max_iter": 100, "confidence": 0.0},
    },
    "BIM": {
        "name": "Basic Iterative Method (BIM)",
        "func": bim_attack,
        "params": {"epsilon": 0.03, "alpha": 0.01, "num_iter": 10},
    },
    "MIM": {
        "name": "Momentum Iterative Method (MIM)",
        "func": mim_attack,
        "params": {"epsilon": 0.06, "alpha": 0.01, "num_iter": 10, "decay": 1.0},
    },
    "SIMBA": {
        "name": "Simple Black-box Adversarial",
        "func": simba_attack,
        "params": {"epsilon": 0.1, "num_iters": 100},
    },
    "DEEPFOOL": {
        "name": "DeepFool",
        "func": deepfool_attack,
        "params": {"max_iter": 50, "overshoot": 0.02},
    },
    "SQUARE": {
        "name": "Square Attack",
        "func": square_attack,
        "params": {"epsilon": 0.1, "num_iters": 100, "p_init": 0.8},
    },
}


INT_PARAMS = {"num_iter", "num_iters", "max_iter"}


def resolve_attack_params(attack_type: str, overrides: dict | None = None) -> dict:
    if attack_type not in ATTACKS:
        raise ValueError(f"Nieznany atak: {attack_type}. Dostępne: {list(ATTACKS)}")

    params = dict(ATTACKS[attack_type]["params"])
    for key, value in (overrides or {}).items():
        if key not in params:
            raise ValueError(f"Nieznany parametr ataku {attack_type}: {key}")
        params[key] = int(value) if key in INT_PARAMS else float(value)
    return params


def run_attack(model, images, labels, attack_type: str, device, params: dict | None = None):
    resolved = resolve_attack_params(attack_type, params)
    spec = ATTACKS[attack_type]
    grad_context = torch.no_grad() if attack_type in GRADIENT_FREE_ATTACKS else torch.enable_grad()
    with grad_context:
        return spec["func"](model, images, labels, **resolved)
