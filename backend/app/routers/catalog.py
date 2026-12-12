from fastapi import APIRouter

from app.core.constants import AVAILABLE_ATTACKS, AVAILABLE_MODELS

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/attacks")
def get_available_attacks():
    return {
        "attacks": [
            {
                "id": attack_id,
                "name": info["name"],
                "description": info.get("description", ""),
                "type": "gradient" if attack_id in ["FGSM", "PGD", "BIM", "MIM", "CARLINI_WAGNER", "DEEPFOOL"] else "black_box",
                "params": info.get("params", []),
            }
            for attack_id, info in AVAILABLE_ATTACKS.items()
        ]
    }


@router.get("/models")
def get_available_models():
    return {
        "models": [
            {
                "id": model_id,
                "name": model_info["name"],
                "description": model_info.get("description", ""),
                "layerCount": model_info["layerCount"],
            }
            for model_id, model_info in AVAILABLE_MODELS.items()
        ]
    }
