import math
import os
import uuid
from datetime import datetime, timezone

from app.core.config import settings
from app.core.constants import AVAILABLE_ATTACKS, AVAILABLE_MODELS
from app.exceptions.tasks import (
    AttackNotAllowedError,
    AttackRequiredError,
    DatasetNotReadyError,
    InvalidAttackParamsError,
    InvalidLimitError,
    InvalidTrainingParamsError,
    TaskNotCancellableError,
    TaskNotFoundError,
    UnknownAttackError,
    UnknownDatasetError,
    UnknownModelError,
)
from app.repositories.custom_model_repository import CustomModelRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.task_result_store import TaskResultStore
from app.schemas import PostTask
from app.services.dataset_service import DatasetService

STATUS_MAP = {"RUNNING": "running", "COMPLETED": "completed", "FAILED": "failed", "CANCELLED": "cancelled"}


class TaskService:
    def __init__(
        self,
        task_repository: TaskRepository,
        custom_model_repository: CustomModelRepository,
        dataset_service: DatasetService,
        task_result_store: TaskResultStore,
        task_queue,
    ):
        self._tasks = task_repository
        self._custom_models = custom_model_repository
        self._datasets = dataset_service
        self._results = task_result_store
        self._task_queue = task_queue

    async def create_task(self, task: PostTask) -> dict:
        custom_model_path = None
        is_custom_model = task.model.startswith(settings.CUSTOM_MODEL_PREFIX)
        if is_custom_model:
            custom_model_id = task.model[len(settings.CUSTOM_MODEL_PREFIX):]
            custom_model = await self._custom_models.find_by_id(custom_model_id)
            if not custom_model or not os.path.exists(custom_model.get("filePath", "")):
                raise UnknownModelError(task.model)
            custom_model_path = custom_model["filePath"]
            layer_count = custom_model.get("layerCount")
            model_name = custom_model.get("name")
        elif task.model not in AVAILABLE_MODELS:
            raise UnknownModelError(task.model)
        else:
            layer_count = AVAILABLE_MODELS[task.model]["layerCount"]
            model_name = AVAILABLE_MODELS[task.model].get("name")

        train_model = task.trainModel if is_custom_model else True
        training_mode = task.trainingMode if train_model else None

        dataset = self._datasets.get(task.datasetId)
        if not dataset:
            raise UnknownDatasetError(task.datasetId)

        dataset_status = dataset.get('status', 'ready')
        if dataset_status != 'ready':
            raise DatasetNotReadyError(dataset_status, dataset.get('error'))

        is_attacked_dataset = bool(dataset.get('isAttacked', False))

        attack_info = {}
        if is_attacked_dataset:
            if task.attack:
                raise AttackNotAllowedError()
        else:
            if not task.attack:
                raise AttackRequiredError()
            if task.attack not in AVAILABLE_ATTACKS:
                raise UnknownAttackError(task.attack)
            attack_info = AVAILABLE_ATTACKS.get(task.attack, {})

        effective_attack = None if is_attacked_dataset else task.attack
        attack_type_label = "Brak (dataset już zaatakowany)" if is_attacked_dataset else attack_info.get('name', task.attack)
        dataset_path = os.path.join(settings.DATASETS_DIR, task.datasetId)
        task_id = str(uuid.uuid4())

        epochs, learning_rate = self._resolve_training_params(task, training_mode)
        attack_params = self._resolve_attack_params(task, attack_info) if effective_attack else None
        freeze_layers = self._resolve_freeze_layers(task, training_mode, layer_count)

        new_task = {
            'id': task_id,
            'name': task.name,
            'model': task.model,
            'modelName': model_name,
            'attack': effective_attack,
            'attackParams': attack_params,
            'attackType': attack_type_label,
            'datasetId': task.datasetId,
            'datasetPath': dataset_path,
            'splitMethod': dataset.get('splitMethod') or '',
            'isAttackedDataset': is_attacked_dataset,
            'trainModel': train_model,
            'trainingMode': training_mode,
            'epochs': epochs,
            'learningRate': learning_rate,
            'freezeLayers': freeze_layers,
            'status': 'queued',
            'progress': 0,
            'startTime': datetime.now(timezone.utc).isoformat()
        }
        await self._tasks.upsert(new_task)

        task_payload = {
            "taskId": task_id,
            "name": task.name,
            "mode": "train" if train_model else "evaluate",
            "trainingMode": training_mode,
            "model": task.model,
            "customModelPath": custom_model_path,
            "attack": effective_attack,
            "attackParams": attack_params,
            "skipAttack": is_attacked_dataset,
            "datasetId": task.datasetId,
            "datasetPath": dataset_path,
            "epochs": epochs,
            "learningRate": learning_rate,
            "freezeLayers": freeze_layers,
            "mappingCsvPath": os.path.join(settings.DATASETS_MAPPING_DIR, f"{task.datasetId}_mapping.csv")
        }
        self._task_queue.send(task_payload)
        return new_task

    def _resolve_training_params(self, task: PostTask, training_mode: str | None) -> tuple[int | None, float | None]:
        if training_mode is None:
            return None, None

        if training_mode == "full":
            default_epochs = settings.TRAINING_EPOCHS_FULL_DEFAULT
            default_learning_rate = settings.TRAINING_LEARNING_RATE_FULL_DEFAULT
        else:
            default_epochs = settings.TRAINING_EPOCHS_DEFAULT
            default_learning_rate = settings.TRAINING_LEARNING_RATE_DEFAULT

        epochs = task.epochs if task.epochs is not None else default_epochs
        learning_rate = task.learningRate if task.learningRate is not None else default_learning_rate

        if not (settings.TRAINING_EPOCHS_MIN <= epochs <= settings.TRAINING_EPOCHS_MAX):
            raise InvalidTrainingParamsError(
                f"Liczba epok musi być w zakresie {settings.TRAINING_EPOCHS_MIN}-{settings.TRAINING_EPOCHS_MAX}."
            )
        if not (settings.TRAINING_LEARNING_RATE_MIN <= learning_rate <= settings.TRAINING_LEARNING_RATE_MAX):
            raise InvalidTrainingParamsError(
                f"Learning rate musi być w zakresie {settings.TRAINING_LEARNING_RATE_MIN}-{settings.TRAINING_LEARNING_RATE_MAX}."
            )

        return epochs, learning_rate

    def _resolve_attack_params(self, task: PostTask, attack_info: dict) -> dict[str, int | float]:
        specs = {spec["key"]: spec for spec in attack_info.get("params", [])}
        provided = task.attackParams or {}

        unknown = sorted(set(provided) - set(specs))
        if unknown:
            raise InvalidAttackParamsError(f"Nieznane parametry ataku {task.attack}: {', '.join(unknown)}.")

        resolved = {}
        for key, spec in specs.items():
            value = provided.get(key, spec["default"])
            if not math.isfinite(value):
                raise InvalidAttackParamsError(f"Parametr {spec['label']} musi być skończoną liczbą.")
            if spec["type"] == "int":
                if float(value) != int(value):
                    raise InvalidAttackParamsError(f"Parametr {spec['label']} musi być liczbą całkowitą.")
                value = int(value)
            else:
                value = float(value)
            if not (spec["min"] <= value <= spec["max"]):
                raise InvalidAttackParamsError(
                    f"Parametr {spec['label']} musi być w zakresie {spec['min']}-{spec['max']}."
                )
            resolved[key] = value

        return resolved

    def _resolve_freeze_layers(self, task: PostTask, training_mode: str | None, layer_count: int | None) -> int | None:
        if training_mode is None or not task.freezeLayers:
            return None
        if training_mode == "full":
            raise InvalidTrainingParamsError("Mrożenie warstw jest dostępne tylko przy fine-tuningu.")
        if task.freezeLayers < 0:
            raise InvalidTrainingParamsError("Liczba zamrożonych warstw nie może być ujemna.")
        if layer_count is not None and task.freezeLayers >= layer_count:
            raise InvalidTrainingParamsError(
                f"Model ma {layer_count} warstw - można zamrozić najwyżej {layer_count - 1}, ostatnia musi się uczyć."
            )
        return task.freezeLayers

    async def list_tasks(self, limit: int | None = None) -> list[dict]:
        if limit is not None and limit <= 0:
            raise InvalidLimitError()
        tasks = await self._tasks.list_all(limit)
        return [self._enrich(t) for t in tasks]

    async def get_task(self, task_id: str) -> dict:
        task = await self._tasks.find_by_id(task_id)
        if not task:
            raise TaskNotFoundError()
        return self._enrich(task)

    async def delete_task(self, task_id: str) -> None:
        deleted = await self._tasks.delete(task_id)
        if not deleted:
            raise TaskNotFoundError()

    async def cancel_task(self, task_id: str) -> dict:
        task = await self.get_task(task_id)
        if task.get("status") not in ("queued", "running"):
            raise TaskNotCancellableError()
        await self._tasks.request_cancel(task_id)
        task["cancelRequested"] = True
        return task

    async def is_cancel_requested(self, task_id: str) -> bool:
        return await self._tasks.is_cancel_requested(task_id)

    async def is_dataset_in_use(self, dataset_id: str) -> bool:
        return self._any_unfinished(await self._tasks.find_by_dataset(dataset_id))

    async def is_model_in_use(self, model_ref: str) -> bool:
        return self._any_unfinished(await self._tasks.find_by_model(model_ref))

    def _any_unfinished(self, tasks: list[dict]) -> bool:
        return any(self._enrich(task).get("status") in ("queued", "running") for task in tasks)

    def _enrich(self, task: dict) -> dict:
        result = self._results.read(task['id'])
        if result is None:
            return task

        task['status'] = STATUS_MAP.get(result.get('status'), task.get('status', 'queued'))
        task['progress'] = result.get('progress', task.get('progress', 0))
        if 'images_processed' in result:
            task['imagesProcessed'] = result['images_processed']
        if 'samples_tested' in result:
            task['totalImages'] = result['samples_tested']
        if 'accuracy' in result:
            task['accuracy'] = result['accuracy']
        if 'clean_accuracy' in result:
            task['cleanAccuracy'] = result['clean_accuracy']
        if 'robust_accuracy' in result:
            task['robustAccuracy'] = result['robust_accuracy']
        if 'attack_success_rate' in result:
            task['attackSuccessRate'] = result['attack_success_rate']
        if 'endTime' in result:
            task['endTime'] = result['endTime']
        if result.get('status') == 'FAILED' and 'error' in result:
            task['error'] = result['error']
        if 'phase' in result:
            task['phase'] = result['phase']
        if 'epoch' in result:
            task['epoch'] = result['epoch']
        if 'total_epochs' in result:
            task['totalEpochs'] = result['total_epochs']
        if 'loss' in result:
            task['loss'] = result['loss']
        if 'final_loss' in result:
            task['finalLoss'] = result['final_loss']
        if 'training_duration_seconds' in result:
            task['trainingDurationSeconds'] = result['training_duration_seconds']
        if 'trained_model_name' in result:
            task['trainedModelName'] = result['trained_model_name']

        return task
