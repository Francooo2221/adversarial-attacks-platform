from tests.api.conftest import create_ready_dataset


def _store_task(fake_task_repository, task_id="t1"):
    fake_task_repository._tasks[task_id] = {"id": task_id, "name": "Zadanie", "status": "queued", "progress": 0}


def test_create_task_on_uploaded_dataset_queues_payload(api, fake_queue):
    dataset_id = create_ready_dataset(api)

    response = api.post("/api/tasks", json={"name": "FGSM", "model": "resnet18", "attack": "FGSM", "datasetId": dataset_id})

    assert response.status_code == 200
    task = response.json()
    assert task["status"] == "queued"
    assert task["splitMethod"] == "auto"
    assert len(fake_queue.sent) == 1
    assert fake_queue.sent[0]["taskId"] == task["id"]
    assert fake_queue.sent[0]["datasetPath"].endswith(dataset_id)
    assert [t["id"] for t in api.get("/api/tasks").json()] == [task["id"]]


def test_create_task_on_processing_dataset_returns_400(api, fake_queue):
    dataset_id = api.post("/api/datasets", json={"name": "W trakcie"}).json()["datasetId"]

    response = api.post("/api/tasks", json={"name": "x", "model": "resnet18", "attack": "FGSM", "datasetId": dataset_id})

    assert response.status_code == 400
    assert response.json()["detail"] == "Dataset jest jeszcze przetwarzany."
    assert fake_queue.sent == []


def test_create_task_with_unknown_attack_returns_400(api):
    dataset_id = create_ready_dataset(api)

    response = api.post("/api/tasks", json={"name": "x", "model": "resnet18", "attack": "NOPE", "datasetId": dataset_id})

    assert response.status_code == 400
    assert response.json()["detail"] == "Nieznany atak: NOPE"


def test_list_tasks_with_non_positive_limit_returns_400(api):
    assert api.get("/api/tasks?limit=0").status_code == 400


def test_list_tasks_with_non_numeric_limit_returns_422(api):
    assert api.get("/api/tasks?limit=abc").status_code == 422


def test_get_task_is_enriched_with_worker_result(api, fake_task_repository, fake_task_result_store):
    _store_task(fake_task_repository)
    fake_task_result_store.write("t1", {"taskId": "t1", "status": "RUNNING", "progress": 40.0, "images_processed": 4, "samples_tested": 10})

    task = api.get("/api/tasks/t1").json()

    assert (task["status"], task["progress"], task["imagesProcessed"], task["totalImages"]) == ("running", 40.0, 4, 10)


def test_delete_task_removes_it_from_list(api, fake_task_repository):
    _store_task(fake_task_repository)

    response = api.delete("/api/tasks/t1")

    assert response.json() == {"status": "deleted", "id": "t1"}
    assert api.get("/api/tasks").json() == []


def test_generate_report_without_result_returns_404(api, fake_task_repository):
    _store_task(fake_task_repository)

    response = api.post("/api/tasks/t1/report/generate")

    assert response.status_code == 404
    assert response.json()["detail"] == "Wynik ataku nie został jeszcze zapisany"


def test_generate_report_for_running_task_returns_400(api, fake_task_repository, fake_task_result_store):
    _store_task(fake_task_repository)
    fake_task_result_store.write("t1", {"taskId": "t1", "status": "RUNNING"})

    response = api.post("/api/tasks/t1/report/generate")

    assert response.status_code == 400
    assert response.json()["detail"] == "Atak nie został jeszcze ukończony"


def test_download_report_before_generation_returns_404(api, fake_task_repository):
    _store_task(fake_task_repository)

    response = api.get("/api/tasks/t1/report")

    assert response.status_code == 404
    assert response.json()["detail"] == "Raport nie istnieje"


def test_generate_then_download_report_returns_pdf_attachment(api, fake_task_repository, fake_task_result_store):
    _store_task(fake_task_repository)
    fake_task_result_store.write("t1", {
        "taskId": "t1", "status": "COMPLETED", "model": "resnet18", "attack_type": "FGSM",
        "clean_accuracy": 90.0, "robust_accuracy": 10.0, "accuracy": 10.0,
    })

    generated = api.post("/api/tasks/t1/report/generate")
    response = api.get("/api/tasks/t1/report")

    assert generated.status_code == 200
    assert generated.json()["robustAccuracy"] == 10.0
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == 'attachment; filename="raport_t1.pdf"'
    assert response.content.startswith(b"%PDF")
