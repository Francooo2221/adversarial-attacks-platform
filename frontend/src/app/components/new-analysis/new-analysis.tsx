import { useEffect, useState } from "react";
import { Button } from "../ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../ui/card";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { ChevronRight, ChevronLeft, Play, Loader2 } from "lucide-react";
import { useNavigate } from "react-router";
import { toast } from "sonner";
import {
  ATTACK_TYPES,
  MODELS,
  STEP_METADATA,
  TRAINING_DEFAULTS,
  defaultAttackParams,
  isAttackParamValid,
  isFreezeLayersValid,
  maxFrozenLayers,
} from "./constants";
import { ModelOption, CustomModel, AttackParams, TrainingMode } from "./types";
import { SelectDataset } from "./steps/dataset-selection";
import { SelectModel } from "./steps/model-selection";
import { AttackSelection } from "./steps/attack-selection";
import { apiFetch, apiFetchJson } from "../../lib/api";

export function NewAnalysis() {
  const [step, setStep] = useState(1);
  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [selectedDatasetIsAttacked, setSelectedDatasetIsAttacked] = useState(false);
  const [selectedModel, setSelectedModel] = useState("");
  const [selectedAttack, setSelectedAttack] = useState("");
  const [attackParams, setAttackParams] = useState<AttackParams>({});
  const [analysisName, setAnalysisName] = useState("");
  const [trainingMode, setTrainingMode] = useState<TrainingMode>("none");
  const [epochs, setEpochs] = useState<number>(TRAINING_DEFAULTS.epochs);
  const [learningRate, setLearningRate] = useState<number>(TRAINING_DEFAULTS.learningRate);
  const [freezeEnabled, setFreezeEnabled] = useState(false);
  const [freezeLayers, setFreezeLayers] = useState(1);
  const [isProcessing, setIsProcessing] = useState(false);
  const [customModelOptions, setCustomModelOptions] = useState<ModelOption[]>([]);

  const navigate = useNavigate();

  useEffect(() => {
    const fetchCustomModels = async () => {
      try {
        const data = await apiFetchJson<CustomModel[]>("/api/custom-models");
        setCustomModelOptions(
          data.map((model) => ({
            id: `custom:${model.modelId}`,
            name: model.name,
            description: `Model użytkownika (${model.fileName})`,
            layerCount: model.layerCount,
          }))
        );
      } catch {
        toast.error("Nie udało się pobrać listy modeli użytkownika.");
      }
    };

    fetchCustomModels();
  }, []);

  const availableModels = [...MODELS, ...customModelOptions];
  const selectedLayerCount = availableModels.find((model) => model.id === selectedModel)?.layerCount;
  const isTraining = trainingMode !== "none";

  const handleTrainingModeChange = (mode: TrainingMode) => {
    setTrainingMode(mode);
    setEpochs(mode === "full" ? TRAINING_DEFAULTS.fullEpochs : TRAINING_DEFAULTS.epochs);
    setLearningRate(mode === "full" ? TRAINING_DEFAULTS.fullLearningRate : TRAINING_DEFAULTS.learningRate);
  };

  const handleModelChange = (modelId: string) => {
    setSelectedModel(modelId);
    const maxFreeze = maxFrozenLayers(availableModels.find((model) => model.id === modelId)?.layerCount);
    if (maxFreeze !== null && freezeLayers > maxFreeze) {
      setFreezeLayers(maxFreeze);
    }
    const isCustomModel = modelId.startsWith("custom:");
    if (!isCustomModel && !isTraining) {
      handleTrainingModeChange("finetune");
    } else if (isCustomModel && !selectedModel.startsWith("custom:")) {
      handleTrainingModeChange("none");
    }
  };

  const handleAttackChange = (attackId: string) => {
    setSelectedAttack(attackId);
    setAttackParams(defaultAttackParams(ATTACK_TYPES.find((attack) => attack.id === attackId)));
  };

  const attackParamsValid = () => {
    const attack = ATTACK_TYPES.find((option) => option.id === selectedAttack);
    return (attack?.params ?? []).every((param) => isAttackParamValid(param, attackParams[param.key]));
  };

  const handleSubmit = async () => {
    try {
      setIsProcessing(true);

      const newTask = {
        name: analysisName.trim() || `Analiza_${selectedModel}_${Date.now()}`,
        model: selectedModel,
        attack: selectedDatasetIsAttacked ? null : selectedAttack,
        ...(selectedDatasetIsAttacked ? {} : { attackParams }),
        datasetId: selectedDatasetId,
        trainModel: isTraining,
        ...(isTraining ? { trainingMode, epochs, learningRate } : {}),
        ...(trainingMode === "finetune" && freezeEnabled ? { freezeLayers } : {}),
      };

      toast.info("Inicjalizacja zadania...");
      await apiFetch("/api/tasks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newTask),
      });

      toast.success("Zadanie utworzone pomyślnie!");
      navigate("/tasks");

    } catch (error) {
      console.error(error);
      toast.error("Wystąpił błąd podczas procesowania.");
    } finally {
      setIsProcessing(false);
    }
  };

  const canGoNext = () => {
    if (step === 1) return selectedDatasetId !== "";
    if (step === 2) {
      const freezeValid = !(trainingMode === "finetune" && freezeEnabled) || isFreezeLayersValid(freezeLayers, selectedLayerCount);
      return selectedModel !== "" && freezeValid;
    }
    if (step === 3) return selectedDatasetIsAttacked || (selectedAttack !== "" && attackParamsValid());
    return false;
  };

  const steps = [
    {
      ...STEP_METADATA[0],
      content: (
        <SelectDataset
          selectedDatasetId={selectedDatasetId}
          onDatasetChange={(id, isAttacked) => {
            setSelectedDatasetId(id);
            setSelectedDatasetIsAttacked(isAttacked);
            setSelectedAttack("");
            setAttackParams({});
          }}
        />
      ),
    },
    {
      ...STEP_METADATA[1],
      content: (
        <SelectModel
          selectedModel={selectedModel}
          models={availableModels}
          onModelChange={handleModelChange}
          trainingMode={trainingMode}
          epochs={epochs}
          learningRate={learningRate}
          freezeEnabled={freezeEnabled}
          freezeLayers={freezeLayers}
          onTrainingModeChange={handleTrainingModeChange}
          onEpochsChange={setEpochs}
          onLearningRateChange={setLearningRate}
          onFreezeEnabledChange={setFreezeEnabled}
          onFreezeLayersChange={setFreezeLayers}
        />
      ),
    },
    {
      ...(selectedDatasetIsAttacked
        ? {
          title: "Podsumowanie analizy",
          description:
            "Dataset jest już zaatakowany. Zostanie wykonana tylko ocena skuteczności modelu na tych danych.",
          progressLabel: "Podsumowanie",
        }
        : STEP_METADATA[2]),
      content: (
        <div className="space-y-6">
          <div className="space-y-2">
            <Label htmlFor="analysis-name">Nazwa analizy (opcjonalnie)</Label>
            <Input
              id="analysis-name"
              placeholder="np. Test odporności ResNet na FGSM"
              value={analysisName}
              onChange={(e) => setAnalysisName(e.target.value)}
            />
          </div>
          {selectedDatasetIsAttacked ? (
            <div className="p-4 border rounded-lg bg-amber-50 text-sm text-amber-700">
              Wybrany dataset jest już zaatakowany. Wybór ataku adwersarialnego jest
              niedostępny. Pominięty zostanie proces ataku i przeprowadzimy tylko
              ocenę skuteczności wybranego modelu na tym datasecie.
            </div>
          ) : (
            <>
              {isTraining && (
                <div className="p-3 border rounded-lg bg-blue-50 text-sm text-blue-700">
                  Wybrany atak zostanie użyty do oceny modelu po zakończeniu treningu.
                </div>
              )}
              <AttackSelection
                selectedAttack={selectedAttack}
                attacks={ATTACK_TYPES}
                onAttackChange={handleAttackChange}
                attackParams={attackParams}
                onAttackParamsChange={setAttackParams}
              />
            </>
          )}
        </div>
      ),
    },
  ];

  const currentStep = steps[step - 1];

  return (
    <div className="max-w-4xl mx-auto">
      <div className="mb-8">
        <div className="flex items-center justify-between">
          {STEP_METADATA.map((_, index) => {
            const num = index + 1;

            return (
              <div key={num} className="flex items-center">
                <div
                  className={`w-10 h-10 rounded-full flex items-center justify-center font-semibold ${num === step
                    ? "bg-blue-600 text-white"
                    : num < step
                      ? "bg-blue-200 text-blue-700"
                      : "bg-gray-200 text-gray-500"
                    }`}
                >
                  {num}
                </div>
                {num < STEP_METADATA.length && (
                  <div
                    className={`w-24 h-1 mx-2 ${num < step ? "bg-blue-200" : "bg-gray-200"
                      }`}
                  />
                )}
              </div>
            );
          })}
        </div>
        <div className="flex justify-between mt-2 text-sm">
          {STEP_METADATA.map((metadata, index) => (
            <span
              key={metadata.progressLabel}
              className={step === index + 1 ? "text-blue-700 font-medium" : "text-gray-500"}
            >
              {metadata.progressLabel}
            </span>
          ))}
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{currentStep.title}</CardTitle>
          <CardDescription>{currentStep.description}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {currentStep.content}

          <div className="flex justify-between pt-6 border-t">
            <Button
              variant="outline"
              onClick={() => setStep(step - 1)}
              disabled={step === 1 || isProcessing}
            >
              <ChevronLeft className="mr-2 h-4 w-4" />
              Wstecz
            </Button>

            {step < 3 ? (
              <Button onClick={() => setStep(step + 1)} disabled={!canGoNext()}>
                Dalej
                <ChevronRight className="ml-2 h-4 w-4" />
              </Button>
            ) : (
              <Button onClick={handleSubmit} disabled={!canGoNext() || isProcessing}>
                {isProcessing ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Play className="mr-2 h-4 w-4" />
                )}
                {isTraining ? "Rozpocznij trening i analizę" : "Rozpocznij analizę"}
              </Button>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}