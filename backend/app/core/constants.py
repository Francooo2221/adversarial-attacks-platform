def _param(key: str, label: str, type_: str, default: float, min_: float, max_: float, step: float, description: str) -> dict:
    return {
        "key": key,
        "label": label,
        "type": type_,
        "default": default,
        "min": min_,
        "max": max_,
        "step": step,
        "description": description,
    }


def _epsilon(default: float) -> dict:
    return _param("epsilon", "Epsilon", "float", default, 0.001, 1.0, 0.001, "Maksymalna wielkość perturbacji (norma L∞)")


def _alpha(default: float) -> dict:
    return _param("alpha", "Alpha (krok)", "float", default, 0.0001, 0.5, 0.0001, "Wielkość pojedynczego kroku iteracji")


def _iterations(key: str, default: int, max_: int = 1000) -> dict:
    return _param(key, "Liczba iteracji", "int", default, 1, max_, 1, "Liczba iteracji ataku")


AVAILABLE_ATTACKS = {
    "FGSM": {
        "name": "Fast Gradient Sign Method",
        "description": "Szybki atak jednokrokowy oparty na znaku gradientu",
        "params": [_epsilon(0.1)],
    },
    "PGD": {
        "name": "Projected Gradient Descent",
        "description": "Iteracyjny atak z projekcją, jeden z najsilniejszych",
        "params": [_epsilon(0.1), _alpha(0.01), _iterations("num_iter", 20)],
    },
    "BIM": {
        "name": "Basic Iterative Method (BIM)",
        "description": "Iteracyjny FGSM, słabszy wariant PGD",
        "params": [_epsilon(0.03), _alpha(0.01), _iterations("num_iter", 10)],
    },
    "MIM": {
        "name": "Momentum Iterative Method (MIM)",
        "description": "PGD z momentum dla ulepszonej transferowalności",
        "params": [
            _epsilon(0.06),
            _alpha(0.01),
            _iterations("num_iter", 10),
            _param("decay", "Decay (momentum)", "float", 1.0, 0.0, 2.0, 0.01, "Współczynnik zaniku momentum"),
        ],
    },
    "CARLINI_WAGNER": {
        "name": "Carlini & Wagner",
        "description": "Atak optymalizacyjny, bardzo skuteczny ale wolny",
        "params": [
            _param("c", "Stała c", "float", 1.0, 0.001, 100.0, 0.001, "Waga kary za normę L2 perturbacji"),
            _param("learning_rate", "Learning rate", "float", 0.01, 0.0001, 1.0, 0.0001, "Krok optymalizatora"),
            _iterations("max_iter", 100),
            _param("confidence", "Confidence (κ)", "float", 0.0, 0.0, 100.0, 0.1, "Wymagany margines pewności błędnej klasyfikacji"),
        ],
    },
    "DEEPFOOL": {
        "name": "DeepFool",
        "description": "Minimalna perturbacja do przecięcia decyzji",
        "params": [
            _iterations("max_iter", 50),
            _param("overshoot", "Overshoot", "float", 0.02, 0.0, 1.0, 0.001, "Nadmiarowe przesunięcie poza granicę decyzyjną"),
        ],
    },
    "SIMBA": {
        "name": "Simple Black-box Adversarial",
        "description": "Black-box atak ze zwykłymi losowymi perturbacjami",
        "params": [_epsilon(0.1), _iterations("num_iters", 100, 10000)],
    },
    "SQUARE": {
        "name": "Square Attack",
        "description": "Black-box z adaptacyjnymi kwadratowymi perturbacjami",
        "params": [
            _epsilon(0.1),
            _iterations("num_iters", 100, 10000),
            _param("p_init", "p_init", "float", 0.8, 0.01, 1.0, 0.01, "Początkowy ułamek obrazu objęty kwadratem"),
        ],
    },
}

AVAILABLE_MODELS = {
    "resnet18": {"name": "ResNet-18", "description": "18-warstwowa sieć rezydualna, szybka i efektywna", "layerCount": 21},
    "resnet50": {"name": "ResNet-50", "description": "50-warstwowa ResNet, bardziej zaawansowana", "layerCount": 54},
    "resnet101": {"name": "ResNet-101", "description": "101-warstwowa ResNet, wysoka dokładność", "layerCount": 105},
    "vgg16": {"name": "VGG-16", "description": "Klasyczna architektura z 16 warstwami konwolucyjnymi", "layerCount": 16},
    "densenet121": {"name": "DenseNet-121", "description": "Sieć gęsto połączona, efektywne użycie parametrów", "layerCount": 121},
    "efficientnet_b0": {"name": "EfficientNet-B0", "description": "Bazowy model EfficientNet, lekki i szybki", "layerCount": 82},
    "efficientnet_b3": {"name": "EfficientNet-B3", "description": "Większy model EfficientNet, wyższa dokładność", "layerCount": 131},
    "mobilenet_v2": {"name": "MobileNet-V2", "description": "Mobilna architektura, zoptymalizowana dla urządzeń", "layerCount": 53},
    "mobilenet_v3_large": {"name": "MobileNet-V3-Large", "description": "Ulepszona wersja MobileNet, dobry balans szybkości/dokładności", "layerCount": 64},
    "inception_v3": {"name": "Inception-V3", "description": "Głębokie sieci Inception, wysokie porównawcze wartości", "layerCount": 98}
}
