from pydantic import BaseModel
from typing import Dict, Any, Literal, Optional


class PostDataset(BaseModel):
    name: str
    splitMethod: Optional[str] = None
    splitConfig: Optional[Dict[str, Any]] = None
    isAttacked: bool = False

class AbortDataset(BaseModel):
    error: Optional[str] = None

class PostTask(BaseModel):
    name: str
    model: str
    attack: Optional[str] = None
    attackParams: Optional[Dict[str, float]] = None
    datasetId: str
    trainModel: bool = False
    trainingMode: Literal["finetune", "full"] = "finetune"
    epochs: Optional[int] = None
    learningRate: Optional[float] = None
    freezeLayers: Optional[int] = None


class RegisterTrainedModel(BaseModel):
    modelId: str
    name: str
    fileName: str
    filePath: str
    layerCount: Optional[int] = None