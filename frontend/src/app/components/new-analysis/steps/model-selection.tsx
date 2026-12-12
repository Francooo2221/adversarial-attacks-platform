import { Card } from "../../ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../../ui/select";
import { Checkbox } from "../../ui/checkbox";
import { Label } from "../../ui/label";
import { Input } from "../../ui/input";
import { RadioGroup, RadioGroupItem } from "../../ui/radio-group";
import { ModelOption, TrainingMode } from "../types";
import { TRAINING_DEFAULTS, TRAINING_MODE_LABELS, isFreezeLayersValid, maxFrozenLayers } from "../constants";

interface Step3ModelProps {
  selectedModel: string;
  models: ModelOption[];
  onModelChange: (value: string) => void;
  trainingMode: TrainingMode;
  epochs: number;
  learningRate: number;
  freezeEnabled?: boolean;
  freezeLayers?: number;
  onTrainingModeChange: (value: TrainingMode) => void;
  onEpochsChange: (value: number) => void;
  onLearningRateChange: (value: number) => void;
  onFreezeEnabledChange?: (value: boolean) => void;
  onFreezeLayersChange?: (value: number) => void;
}

export function SelectModel({
  selectedModel,
  models,
  onModelChange,
  trainingMode,
  epochs,
  learningRate,
  freezeEnabled = false,
  freezeLayers = 1,
  onTrainingModeChange,
  onEpochsChange,
  onLearningRateChange,
  onFreezeEnabledChange = () => { },
  onFreezeLayersChange = () => { },
}: Step3ModelProps) {
  const activeModel = models.find((model) => model.id === selectedModel);
  const isCustomModel = selectedModel.startsWith("custom:");
  const maxFreeze = maxFrozenLayers(activeModel?.layerCount);
  const modeOptions: { value: TrainingMode; label: string; description: string }[] = [
    {
      value: "finetune",
      label: TRAINING_MODE_LABELS.finetune,
      description: isCustomModel
        ? "Model startuje z obecnych wag i dopasowuje się do wybranego datasetu."
        : "Model startuje z wag wyuczonych na ImageNet i dopasowuje się do wybranego datasetu. Szybkie i działa przy małych zbiorach.",
    },
    {
      value: "full",
      label: TRAINING_MODE_LABELS.full,
      description: isCustomModel
        ? "Model uczy się od zera na losowych wagach, a przesłany plik pozostaje bez zmian. Wymaga dużego zbioru i znacznie więcej czasu."
        : "Model uczy się od zera na losowych wagach. Wymaga dużego zbioru i znacznie więcej czasu.",
    },
    ...(isCustomModel
      ? [{
        value: "none" as const,
        label: "Model jest już w pełni wyuczony",
        description: "Bez treningu - od razu ocena odporności modelu.",
      }]
      : []),
  ];

  const handleFreezeLayersChange = (value: number) => {
    onFreezeLayersChange(maxFreeze !== null && value > maxFreeze ? maxFreeze : value);
  };

  return (
    <div className="space-y-4">
      <Select value={selectedModel} onValueChange={onModelChange}>
        <SelectTrigger>
          <SelectValue placeholder="Wybierz model..." />
        </SelectTrigger>
        <SelectContent>
          {models.map((model) => (
            <SelectItem key={model.id} value={model.id}>
              {model.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      {activeModel && (
        <Card className="mt-4 p-4 border rounded-lg bg-blue-50">
          <p className="text-sm text-blue-700">
            Wybrany model: <span className="font-semibold">{activeModel.name}</span>
          </p>
          <p className="text-xs text-blue-600 mt-1">{activeModel.description}</p>
        </Card>
      )}

      {activeModel && (
        <div className="space-y-2 pt-2">
          <p className="text-sm font-medium">Sposób przygotowania modelu</p>
          <RadioGroup value={trainingMode} onValueChange={(value) => onTrainingModeChange(value as TrainingMode)}>
            {modeOptions.map((option) => (
              <div key={option.value} className="flex items-start space-x-3 p-4 border rounded-lg hover:bg-gray-50 cursor-pointer">
                <RadioGroupItem value={option.value} id={`training-mode-${option.value}`} className="mt-1" />
                <div className="flex-1">
                  <Label htmlFor={`training-mode-${option.value}`} className="cursor-pointer">
                    <div>
                      <div className="font-medium">{option.label}</div>
                      <div className="text-sm text-gray-500 mt-1">{option.description}</div>
                    </div>
                  </Label>
                </div>
              </div>
            ))}
          </RadioGroup>
        </div>
      )}

      {trainingMode !== "none" && selectedModel && (
        <div className="grid grid-cols-2 gap-4 p-4 border rounded-lg bg-gray-50">
          <div className="space-y-2">
            <Label htmlFor="epochs">Liczba epok</Label>
            <Input
              id="epochs"
              type="number"
              min={TRAINING_DEFAULTS.epochsMin}
              max={TRAINING_DEFAULTS.epochsMax}
              value={epochs}
              onChange={(e) => onEpochsChange(Number(e.target.value))}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="learning-rate">Learning rate</Label>
            <Input
              id="learning-rate"
              type="number"
              step="0.00001"
              min={TRAINING_DEFAULTS.learningRateMin}
              max={TRAINING_DEFAULTS.learningRateMax}
              value={learningRate}
              onChange={(e) => onLearningRateChange(Number(e.target.value))}
            />
          </div>
          {trainingMode === "finetune" && <div className="col-span-2 space-y-2">
            <div className="flex items-center space-x-2">
              <Checkbox
                id="freeze-layers"
                checked={freezeEnabled}
                onCheckedChange={(checked) => onFreezeEnabledChange(checked === true)}
              />
              <Label htmlFor="freeze-layers" className="cursor-pointer">
                Zamroź początkowe warstwy modelu
              </Label>
            </div>
            {freezeEnabled && (
              <div className="space-y-2">
                <Label htmlFor="freeze-layers-count">Liczba zamrożonych warstw</Label>
                <Input
                  id="freeze-layers-count"
                  type="number"
                  min={1}
                  max={maxFreeze ?? undefined}
                  step={1}
                  value={freezeLayers}
                  onChange={(e) => handleFreezeLayersChange(Number(e.target.value))}
                />
                <p className="text-xs text-gray-500">
                  {maxFreeze !== null
                    ? `Model ma ${activeModel?.layerCount} warstw (Conv/Linear) - możesz zamrozić od 1 do ${maxFreeze}.`
                    : "Liczba warstw tego modelu nie jest znana - zostanie sprawdzona przy starcie treningu."}{" "}
                  Zamrożone warstwy nie zmieniają się podczas treningu, ostatnia (klasyfikator) zawsze się uczy.
                </p>
                {!isFreezeLayersValid(freezeLayers, activeModel?.layerCount) && (
                  <p className="text-xs text-red-600">
                    {maxFreeze !== null
                      ? `Podaj liczbę całkowitą od 1 do ${maxFreeze}.`
                      : "Podaj liczbę całkowitą co najmniej 1."}
                  </p>
                )}
              </div>
            )}
          </div>}
        </div>
      )}
    </div>
  );
}

