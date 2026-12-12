import { AttackOption, AttackParams, AttackParamSpec, ModelOption, StepMetadata } from "./types";
import { apiFetch } from "../../lib/api";

export let MODELS: ModelOption[] = [];
export let ATTACK_TYPES: AttackOption[] = [];

export const ATTACK_TYPE_LABELS = {
  "gradient": "Gradient-based (White-box)",
  "black_box": "Black-box (bez gradientów)",
} as const;

export const TRAINING_DEFAULTS = {
  epochs: 3,
  epochsMin: 1,
  epochsMax: 50,
  learningRate: 0.0001,
  learningRateMin: 0.00001,
  learningRateMax: 0.1,
  fullEpochs: 20,
  fullLearningRate: 0.001,
} as const;

export const TRAINING_MODE_LABELS: Record<string, string> = {
  finetune: "Fine-tuning",
  full: "Pełne uczenie",
};

export const STEP_METADATA: StepMetadata[] = [
  {
    title: "Wybierz dataset",
    description: "Wybierz dataset do analizy",
    progressLabel: "Wybór datasetu",
  },
  {
    title: "Wybierz model analizy",
    description: "Wybierz model uczenia maszynowego do analizy obrazów",
    progressLabel: "Wybór modelu",
  },
  {
    title: "Wybierz typ ataku adwersarialnego",
    description: "Wybierz metodę ataku adwersarialnego do zastosowania",
    progressLabel: "Typ ataku",
  },
];

export function defaultAttackParams(attack: AttackOption | undefined): AttackParams {
  return Object.fromEntries((attack?.params ?? []).map((param) => [param.key, param.default]));
}

export function isAttackParamValid(param: AttackParamSpec, value: number | undefined): boolean {
  if (value === undefined || !Number.isFinite(value)) return false;
  if (param.type === "int" && !Number.isInteger(value)) return false;
  return value >= param.min && value <= param.max;
}

export function maxFrozenLayers(layerCount: number | null | undefined): number | null {
  return layerCount ? layerCount - 1 : null;
}

export function isFreezeLayersValid(value: number, layerCount: number | null | undefined): boolean {
  const max = maxFrozenLayers(layerCount);
  return Number.isInteger(value) && value >= 1 && (max === null || value <= max);
}

export async function loadModelsAndAttacks() {
  try {
    const [modelsRes, attacksRes] = await Promise.all([
      apiFetch("/api/models"),
      apiFetch("/api/attacks"),
    ]);

    if (modelsRes.ok) {
      const modelsData = await modelsRes.json();
      MODELS = modelsData.models;
    }

    if (attacksRes.ok) {
      const attacksData = await attacksRes.json();
      ATTACK_TYPES = attacksData.attacks;
    }
  } catch (error) {
    console.error("Błąd przy ładowaniu modeli/ataków z backendu:", error);
  }
}
