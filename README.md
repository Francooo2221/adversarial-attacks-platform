# Platform for Testing Adversarial Attacks

An engineering platform for evaluating the robustness of image-based
recognition models against adversarial attacks. It supports two workflows:

1. **Evaluation** — measure how a given model (pretrained or user-supplied)
   performs against a selected adversarial attack.
2. **Training + evaluation** — fine-tune a model on clean data, then
   immediately evaluate the resulting model's robustness against a selected
   attack.

## Table of contents

- [Architecture](#architecture)
- [Getting started](#getting-started)
- [Usage scenarios](#usage-scenarios)
- [Data flow](#data-flow)
- [Backend API](#backend-api)
- [Repository layout](#repository-layout)
- [Testing](#testing)
- [Attacks and models](#attacks-and-models)
- [Known limitations](#known-limitations)

## Architecture

| Service | Technology | Port | Responsibility |
|---|---|---|---|
| `frontend` | React + Vite | 5173 | UI: analysis wizard, task list, datasets, models |
| `backend` | FastAPI | 3000 | REST API, validation, MongoDB metadata, task queueing |
| `worker` | Python + Dramatiq | - | Queue consumer: training and/or adversarial evaluation |
| `rabbitmq` | RabbitMQ | 5672 (AMQP), 15672 (UI) | Task queue between backend and worker |
| `mongo` | MongoDB | 27017 | Metadata for datasets, tasks, models, reports |
| `mongo-express` | Mongo Express | 8081 | Database inspection UI |

```mermaid
flowchart LR
    UI[Frontend] -->|REST| API[Backend FastAPI]
    API -->|writes metadata| Mongo[(MongoDB)]
    API -->|publishes task| MQ[[RabbitMQ]]
    MQ --> Worker[Worker Dramatiq]
    Worker -->|writes results JSON/PNG| Shared[(/shared volume)]
    Worker -->|registers trained model| API
    API -->|reads results| Shared
    UI -->|status/report| API
```

The backend and worker communicate exclusively through:
- **RabbitMQ** (backend → worker: task dispatch),
- **a shared volume `/shared`** (worker → backend: result and model files),
- **an internal HTTP endpoint** (worker → backend: registering a trained model).

The backend never performs ML computation itself — all training and attack
logic lives in the worker.

## Getting started

Without an NVIDIA GPU the worker runs on CPU:

```bash
docker compose up --build
```

With an NVIDIA GPU use `docker-compose.nvidia.yml`. It starts the same stack, builds PyTorch
with CUDA 13 (`cu130`) and passes the GPU to the worker:

```bash
docker compose -f docker-compose.nvidia.yml up --build
```

For drivers older than 580 or GPUs older than GTX 16 / RTX 20 use the CUDA 12.6 build:

```bash
TORCH_INDEX_URL=https://download.pytorch.org/whl/cu126 docker compose -f docker-compose.nvidia.yml up --build
```

```powershell
$env:TORCH_INDEX_URL = "https://download.pytorch.org/whl/cu126"; docker compose -f docker-compose.nvidia.yml up --build
```

Requirements for NVIDIA: Docker Desktop with the WSL2 backend on Windows, NVIDIA Container
Toolkit on Linux.

To check that the worker sees the GPU:

```bash
docker compose -f docker-compose.nvidia.yml exec worker python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
```

Once running:
- Frontend: http://localhost:5173
- Backend API: http://localhost:3000
- RabbitMQ management UI: http://localhost:15672 (guest/guest)
- Mongo Express: http://localhost:8081 (webuser/webpass)

## Usage scenarios

In the "New Analysis" wizard, the user selects a dataset, a model, and an
attack. On the model selection step, a checkbox — **"Train this model before
the attack test"** — switches between two modes:

### 1. Evaluation only (`mode: evaluate`)
The selected model is evaluated as-is: first on clean images, then on images
perturbed by the selected attack. Result: `clean_accuracy` vs
`robust_accuracy`.

Available for custom models only ("the model is already fully trained").

### 2. Training + evaluation (`mode: train`)
1. The model is trained exclusively on **clean** images from the `train`
   split (no attack is applied during training) for a configured number of
   epochs and learning rate. `trainingMode` selects how training starts:
   - `finetune` — keeps the current weights (ImageNet for catalog models).
     BatchNorm statistics stay fixed.
   - `full` — trains from scratch on random weights; BatchNorm statistics are
     learned from the dataset. Custom models have their weights reset, and the
     task fails with a clear error if a layer cannot be reset automatically.
2. The resulting model is saved and **automatically registered as a custom
   model** in the backend, making it available for reuse on other datasets
   and attacks.
3. The newly trained model is immediately evaluated using the same procedure
   as scenario 1.

An attack selection is mandatory in both modes (unless the dataset is
already marked as attacked, in which case the backend skips the attack step
and evaluates the model directly against the pre-attacked images in the
dataset's `attacked_test` folder).

Training parameter limits: epochs 1-50 (default 3 for `finetune`, 20 for
`full`), learning rate 0.00001-0.1 (default 0.0001 for `finetune`, 0.001 for
`full`), validated by the backend before the task is dispatched to the worker.

Optionally the first N layers can be frozen during fine-tuning (`freezeLayers`);
freezing is rejected in `full` mode.
A layer is a `Conv2d`/`Linear` module counted from the input; each layer is frozen
together with the modules that follow it (e.g. BatchNorm, kept in eval mode).
The last layer (the classifier) always trains, so N must be lower than the model's
layer count. The count is known for catalog models and for models trained in the
platform, and the UI caps the input at that value. For uploaded `.pt` models the
worker checks it and fails the task with a clear error.

## Data flow

1. Frontend sends `POST /api/tasks` with `model`, `attack`, `datasetId`,
   `trainModel`, `trainingMode`, and optionally `epochs`/`learningRate`.
2. The backend validates the dataset, model, attack, and training
   parameters, persists the task in MongoDB (`status: queued`), and
   publishes a message to the `worker_queue`.
3. The worker consumes the message and runs `run_training(...)` or
   `run_evaluation(...)` depending on the `mode` field.
4. The worker periodically writes progress to
   `/shared/results/{taskId}.json`.
5. The frontend polls `GET /api/tasks`; the backend enriches the stored task
   with data from that file (progress, epoch, loss, accuracy, errors).
6. On completion, `POST /api/tasks/{id}/report/generate` produces a report
   (JSON and downloadable PDF), including training parameters when
   applicable.

## Backend API

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/tasks` | Create a task (evaluation, or training + evaluation) |
| `GET` | `/api/tasks` | List tasks |
| `GET` | `/api/tasks/{id}` | Get task details |
| `DELETE` | `/api/tasks/{id}` | Delete a task |
| `POST` | `/api/tasks/{id}/report/generate` | Generate a report |
| `GET` | `/api/tasks/{id}/report` | Download the report PDF |
| `GET` | `/api/datasets` | List datasets |
| `POST` | `/api/datasets` | Register a dataset |
| `GET` | `/api/datasets/{id}/mapping` | Download the class-mapping CSV |
| `GET` | `/api/custom-models` | List user-supplied models |
| `DELETE` | `/api/custom-models/{id}` | Delete a user-supplied model |
| `POST` | `/api/internal/custom-models` | *(internal)* register a model after training; called by the worker |
| `POST` | `/api/upload` | Upload a dataset (chunked) |
| `POST` | `/api/models/upload` | Upload a custom model `.pt`/`.pth` (chunked) |
| `GET` | `/api/attacks` | Catalog of available attacks (for the UI) |
| `GET` | `/api/models` | Catalog of available standard models (for the UI) |

## Repository layout

```
backend/                  FastAPI - API, validation, MongoDB, task queueing
  app/
    routers/               HTTP endpoints
    services/               business logic
    repositories/           MongoDB and filesystem access
    exceptions/             domain exceptions -> HTTP status codes
    core/                   configuration and catalog constants (for the UI)

worker/                   RabbitMQ consumer - training and adversarial attacks
  config.py                /shared paths, RabbitMQ broker, normalization constants
  datasets.py               dataset image discovery and transforms
  evaluation.py             model evaluation (clean vs attacked)
  training.py                fine-tuning, followed by evaluation
  results.py                 progress/result persistence under /shared/results
  backend_client.py          HTTP callback to the backend after training
  worker.py                  Dramatiq entry point (single `execute_task` actor)
  attacks/                    attack implementations and registry (`ATTACKS`)
  models/model_loader.py      torchvision/custom model loading and normalization wrapper

frontend/                 React + Vite - UI
  src/app/components/
    new-analysis.tsx         wizard: dataset -> model (+ training) -> attack
    tasks.tsx                  task list, progress, reports
    datasets.tsx, custom-models.tsx
  src/test/                  Vitest setup, MSW mock backend and fixtures

contracts/                JSON Schemas for backend <-> worker messages and result files
e2e/                      Playwright end-to-end tests against the docker compose stack
```

## Testing

| Level | Where | Tools | What it covers |
|---|---|---|---|
| Unit | `backend/tests/unit`, `worker/tests/unit` | pytest | services, attacks, training/evaluation logic in isolation |
| Component (API) | `backend/tests/api` | pytest + FastAPI `TestClient` | HTTP endpoints with real services and fake repositories/queue |
| Component (UI) | `frontend/src/**/*.test.tsx` | Vitest, Testing Library, user-event, MSW | React components against a mocked backend |
| Contract | `backend/tests/contract`, `worker/tests/contract` | pytest + `jsonschema` | both sides of the queue payload, result file and model-registration contracts in `contracts/` |
| Integration | `backend/tests/integration`, `worker/tests/integration` | pytest + testcontainers | real MongoDB and RabbitMQ; the real Dramatiq worker consuming queue messages |
| End-to-end | `e2e/tests/smoke`, `e2e/tests/flows` | Playwright | the whole stack in docker compose, driven through the browser |

```bash
# Unit + component + contract (fast, no Docker)
cd backend && pytest
cd worker && pytest
cd frontend && npm run test:run

# Integration (needs a running Docker daemon)
cd backend && pytest -m integration
cd worker && pytest -m integration

# End-to-end (from e2e/)
npm ci && npx playwright install chromium
npm run stack:up          # builds and starts the stack as project "advtest-e2e"
npm run fixtures:model    # generates a small random-weight model inside the worker image
npm run test:smoke        # @smoke: UI + backend, no waiting for the worker
npm run test:slow         # @slow: full flows with the worker (training, attacks, reports)
npm run stack:down        # removes the E2E containers and volumes
```

The E2E stack uses the same host ports as the development stack (3000, 5173, 5672, 27017),
so stop one before starting the other. In CI, smoke tests run on every push; the full suite
runs on pull requests to `main` and on manual dispatch.

## Attacks and models

Available attacks (`worker/attacks`): `FGSM`, `PGD`, `BIM`, `MIM`,
`CARLINI_WAGNER`, `DEEPFOOL` (white-box, gradient-based) and `SIMBA`,
`SQUARE` (black-box, gradient-free).

Available architectures: `resnet18/50/101`, `vgg16`, `densenet121`,
`efficientnet_b0/b3`, `mobilenet_v2`, `mobilenet_v3_large`, `inception_v3`
(ImageNet-pretrained), plus any user-supplied model saved with
`torch.save(model, ...)`.

**Normalization note:** images are loaded in the `[0, 1]` range (no
`transforms.Normalize`). ImageNet normalization (mean/std) is applied inside
the model itself (`NormalizedModel` in `worker/models/model_loader.py`), so
every attack — which bounds perturbations to `[0, 1]` — operates on the
correct pixel value range. Models saved after training store only the raw
backbone (without the wrapper), preserving a consistent `.pt` file contract.