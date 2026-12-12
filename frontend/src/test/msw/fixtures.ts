export const catalogModels = [
  { id: "resnet18", name: "ResNet-18", description: "18-warstwowa sieć rezydualna", layerCount: 21 },
  { id: "mobilenet_v2", name: "MobileNet-V2", description: "Mobilna architektura", layerCount: 53 },
];

export const catalogAttacks = [
  {
    id: "FGSM",
    name: "Fast Gradient Sign Method",
    description: "Szybki atak jednokrokowy",
    type: "gradient",
    params: [
      { key: "epsilon", label: "Epsilon", type: "float", default: 0.1, min: 0.001, max: 1, step: 0.001, description: "Maksymalna wielkość perturbacji" },
    ],
  },
  {
    id: "SQUARE",
    name: "Square Attack",
    description: "Black-box z kwadratowymi perturbacjami",
    type: "black_box",
    params: [
      { key: "epsilon", label: "Epsilon", type: "float", default: 0.1, min: 0.001, max: 1, step: 0.001, description: "Maksymalna wielkość perturbacji" },
      { key: "num_iters", label: "Liczba iteracji", type: "int", default: 100, min: 1, max: 10000, step: 1, description: "Liczba iteracji ataku" },
    ],
  },
];

export const readyDataset = {
  datasetId: "ds-ready-0001",
  name: "Koty i psy",
  splitMethod: "auto",
  splitConfig: { trainRatio: 70, valRatio: 15, testRatio: 15 },
  isAttacked: false,
  status: "ready",
  error: null,
};

export const attackedDataset = {
  datasetId: "ds-attacked-0001",
  name: "Zaatakowane znaki",
  splitMethod: "manual",
  splitConfig: {},
  isAttacked: true,
  status: "ready",
  error: null,
};

export const processingDataset = {
  datasetId: "ds-processing-0001",
  name: "W trakcie",
  splitMethod: "auto",
  splitConfig: {},
  isAttacked: false,
  status: "processing",
  error: null,
};

export const failedDataset = {
  datasetId: "ds-failed-0001",
  name: "Zepsuty",
  splitMethod: "manual",
  splitConfig: {},
  isAttacked: false,
  status: "failed",
  error: "Nie znaleziono żadnych zdjęć w przesłanym pliku ZIP.",
};

export const customModel = {
  modelId: "model-0001",
  name: "Mój ResNet",
  fileName: "resnet.pt",
  filePath: "/shared/models/model-0001_resnet.pt",
  uploadedAt: "2026-10-12T10:00:00+00:00",
};

const baseTask = {
  model: "resnet18",
  attack: "FGSM",
  attackParams: { epsilon: 0.1 },
  attackType: "Fast Gradient Sign Method",
  datasetId: readyDataset.datasetId,
  datasetPath: `/shared/datasets/${readyDataset.datasetId}`,
  splitMethod: "auto",
  isAttackedDataset: false,
  trainModel: false,
  epochs: null,
  learningRate: null,
  startTime: "2026-10-12T09:00:00+00:00",
};

export const queuedTask = { ...baseTask, id: "task-queued", name: "Analiza w kolejce", status: "queued", progress: 0 };

export const runningTask = {
  ...baseTask,
  id: "task-running",
  name: "Analiza w toku",
  status: "running",
  progress: 40,
  imagesProcessed: 4,
  totalImages: 10,
};

export const trainingTask = {
  ...baseTask,
  id: "task-training",
  name: "Trening w toku",
  status: "running",
  trainModel: true,
  trainingMode: "finetune",
  epochs: 3,
  learningRate: 0.0001,
  phase: "TRAINING",
  progress: 33.3,
  epoch: 1,
  totalEpochs: 3,
  loss: 0.6931,
};

export const completedTask = {
  ...baseTask,
  id: "task-completed",
  name: "Analiza zakończona",
  status: "completed",
  progress: 100,
  imagesProcessed: 10,
  totalImages: 10,
  accuracy: 12.5,
  cleanAccuracy: 87.5,
  robustAccuracy: 12.5,
  endTime: "2026-10-12T10:00:00+00:00",
};

export const failedTask = {
  ...baseTask,
  id: "task-failed",
  name: "Analiza z błędem",
  status: "failed",
  progress: 45,
  error: "Nie znaleziono obrazów w: /shared/datasets/x",
  endTime: "2026-10-12T10:05:00+00:00",
};
