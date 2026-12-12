import pytest

from tests.contract.conftest import example_names, load_example


@pytest.mark.parametrize("name", example_names("task_payload_"))
def test_task_payload_examples_are_valid(name, task_payload_validator):
    task_payload_validator.validate(load_example(name))


@pytest.mark.parametrize("name", example_names("task_result_"))
def test_task_result_examples_are_valid(name, task_result_validator):
    task_result_validator.validate(load_example(name))


def test_register_model_example_is_valid(register_model_validator):
    register_model_validator.validate(load_example("register_model.json"))


def test_schema_rejects_payload_with_unknown_field(task_payload_validator):
    payload = load_example("task_payload_evaluate.json") | {"unexpected": 1}
    assert not task_payload_validator.is_valid(payload)


def test_schema_rejects_evaluate_payload_with_training_params(task_payload_validator):
    payload = load_example("task_payload_evaluate.json") | {"epochs": 3}
    assert not task_payload_validator.is_valid(payload)


def test_schema_rejects_evaluate_payload_with_training_mode(task_payload_validator):
    payload = load_example("task_payload_evaluate.json") | {"trainingMode": "full"}
    assert not task_payload_validator.is_valid(payload)


def test_schema_rejects_train_payload_without_training_mode(task_payload_validator):
    payload = load_example("task_payload_train.json") | {"trainingMode": None}
    assert not task_payload_validator.is_valid(payload)


def test_schema_rejects_full_training_with_frozen_layers(task_payload_validator):
    payload = load_example("task_payload_train_full.json") | {"freezeLayers": 1}
    assert not task_payload_validator.is_valid(payload)


def test_schema_rejects_completed_result_without_accuracy(task_result_validator):
    result = load_example("task_result_completed.json")
    del result["accuracy"]
    assert not task_result_validator.is_valid(result)


def test_schema_rejects_cancelled_result_without_end_time(task_result_validator):
    result = load_example("task_result_cancelled.json")
    del result["endTime"]
    assert not task_result_validator.is_valid(result)


def test_schema_rejects_failed_result_without_error(task_result_validator):
    result = load_example("task_result_failed.json")
    del result["error"]
    assert not task_result_validator.is_valid(result)
