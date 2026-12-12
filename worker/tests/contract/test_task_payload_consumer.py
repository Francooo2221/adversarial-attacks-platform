import pytest

import training
from tests.contract.conftest import example_names, load_example
from worker import worker


@pytest.fixture(autouse=True)
def _isolate(small_input, pretrained_models_as_tiny, monkeypatch):
    monkeypatch.setattr(training, "register_trained_model", lambda *a, **k: None)


@pytest.mark.parametrize("name", example_names("task_payload_"))
def test_worker_completes_every_contract_payload(name, contract_dataset, custom_model_file, recorded_results, task_result_validator):
    payload = load_example(name) | {"datasetPath": contract_dataset}
    if payload["customModelPath"]:
        payload["customModelPath"] = custom_model_file

    worker.execute_task(payload)

    final = recorded_results[-1]
    assert final["status"] == "COMPLETED", final.get("error")
    assert final["taskId"] == payload["taskId"]
    for document in recorded_results:
        task_result_validator.validate(document)


def test_attacked_dataset_payload_is_evaluated_without_running_attack(contract_dataset, recorded_results, monkeypatch):
    import evaluation

    monkeypatch.setattr(evaluation, "run_attack", lambda *a, **k: pytest.fail("atak nie powinien być uruchamiany"))
    payload = load_example("task_payload_attacked.json") | {"datasetPath": contract_dataset}

    worker.execute_task(payload)

    assert recorded_results[-1]["status"] == "COMPLETED"
