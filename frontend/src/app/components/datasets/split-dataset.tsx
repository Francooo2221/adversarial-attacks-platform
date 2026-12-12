import { Label } from "../ui/label";
import { RadioGroup, RadioGroupItem } from "../ui/radio-group";
import { Input } from "../ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue
} from "../ui/select";
import { SplitMethod } from "../../types";

interface SplitProps {
  splitMethod: SplitMethod;
  onSplitMethodChange: (value: SplitMethod) => void;
  availableFolders?: string[];
  isAttacked?: boolean;

  trainRatio: number;
  valRatio: number;
  testRatio: number;
  onTrainRatioChange: (val: number) => void;
  onValRatioChange: (val: number) => void;
  onTestRatioChange: (val: number) => void;

  manualTrainFolder: string;
  manualValFolder: string;
  manualTestFolder: string;
  onManualTrainFolderChange: (val: string) => void;
  onManualValFolderChange: (val: string) => void;
  onManualTestFolderChange: (val: string) => void;

  manualAttackedTestFolder?: string;
  onManualAttackedTestFolderChange?: (val: string) => void;
}

export function SplitDataset({
  splitMethod,
  onSplitMethodChange,
  availableFolders,
  isAttacked = false,
  trainRatio,
  valRatio,
  testRatio,
  onTrainRatioChange,
  onValRatioChange,
  onTestRatioChange,
  manualTrainFolder,
  manualValFolder,
  manualTestFolder,
  onManualTrainFolderChange,
  onManualValFolderChange,
  onManualTestFolderChange,
  manualAttackedTestFolder = "",
  onManualAttackedTestFolderChange
}: SplitProps) {
  const foldersToList = availableFolders ?? [];
  const effectiveSplitMethod = isAttacked ? "manual" : splitMethod;
  return (
    <div className="space-y-6">
      {!isAttacked && (
        <RadioGroup value={splitMethod} onValueChange={(value) => onSplitMethodChange(value as SplitMethod)}>
          <div className="flex items-start space-x-3 p-4 border rounded-lg hover:bg-gray-50 cursor-pointer">
            <RadioGroupItem value="auto" id="auto" className="mt-1" />
            <div className="flex-1">
              <Label htmlFor="auto" className="cursor-pointer">
                <div className="font-medium">Automatyczny podział</div>
                <div className="text-sm text-gray-500 mt-1">
                  Aplikacja podzieli wybrany folder ze zdjęciami w podanych przez Ciebie proporcjach.
                </div>
              </Label>
            </div>
          </div>

          <div className="flex items-start space-x-3 p-4 border rounded-lg hover:bg-gray-50 cursor-pointer">
            <RadioGroupItem value="manual" id="manual" className="mt-1" />
            <div className="flex-1">
              <Label htmlFor="manual" className="cursor-pointer">
                <div className="font-medium">Ręczny podział</div>
                <div className="text-sm text-gray-500 mt-1">Dostarczysz już podzielone zbiory (treningowy, walidacyjny, testowy) we wskazanych folderach.</div>
              </Label>
            </div>
          </div>
        </RadioGroup>
      )}

      {effectiveSplitMethod === "auto" && (
        <div className="mt-4 p-4 border rounded-lg bg-gray-50 space-y-4">
          <div className="space-y-2">
            <Label>Zbiór treningowy (%)</Label>
            <Input
              type="number"
              placeholder="70"
              value={trainRatio}
              onChange={(e) => onTrainRatioChange(Number(e.target.value))}
            />
          </div>
          <div className="space-y-2">
            <Label>Zbiór walidacyjny (%)</Label>
            <Input
              type="number"
              placeholder="15"
              value={valRatio}
              onChange={(e) => onValRatioChange(Number(e.target.value))}
            />
          </div>
          <div className="space-y-2">
            <Label>Zbiór testowy (%)</Label>
            <Input
              type="number"
              placeholder="15"
              value={testRatio}
              onChange={(e) => onTestRatioChange(Number(e.target.value))}
            />
          </div>
        </div>
      )}

      {effectiveSplitMethod === "manual" && (
        <div className="mt-4 p-4 border rounded-lg bg-gray-50 space-y-4">
          {foldersToList.length === 0 && (
            <p className="text-sm text-amber-600">
              Nie wykryto podfolderów w wybranym folderze. Wróć do poprzedniego kroku i wybierz folder
              zawierający oddzielne podfoldery dla zbioru treningowego, walidacyjnego i testowego
              {isAttacked ? " i zaatakowanego testowego" : ""}
              (a w każdym z nich foldery klas, np. angry, happy).
            </p>
          )}
          <div className="space-y-2">
            <Label>Folder zbioru treningowego</Label>
            <Select value={manualTrainFolder} onValueChange={onManualTrainFolderChange} disabled={foldersToList.length === 0}>
              <SelectTrigger className="bg-white">
                <SelectValue placeholder="Wybierz folder" />
              </SelectTrigger>
              <SelectContent>
                {foldersToList.map((folder) => (
                  <SelectItem key={folder} value={folder}>
                    {folder}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label>Folder zbioru walidacyjnego</Label>
            <Select value={manualValFolder} onValueChange={onManualValFolderChange} disabled={foldersToList.length === 0}>
              <SelectTrigger className="bg-white">
                <SelectValue placeholder="Wybierz folder" />
              </SelectTrigger>
              <SelectContent>
                {foldersToList.map((folder) => (
                  <SelectItem key={folder} value={folder}>
                    {folder}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label>Folder zbioru testowego</Label>
            <Select value={manualTestFolder} onValueChange={onManualTestFolderChange} disabled={foldersToList.length === 0}>
              <SelectTrigger className="bg-white">
                <SelectValue placeholder="Wybierz folder" />
              </SelectTrigger>
              <SelectContent>
                {foldersToList.map((folder) => (
                  <SelectItem key={folder} value={folder}>
                    {folder}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          {isAttacked && (
            <div className="space-y-2">
              <Label>Folder ze zaatakowanymi zdjęciami testowymi</Label>
              <Select
                value={manualAttackedTestFolder}
                onValueChange={onManualAttackedTestFolderChange}
                disabled={foldersToList.length === 0}
              >
                <SelectTrigger className="bg-white">
                  <SelectValue placeholder="Wybierz folder" />
                </SelectTrigger>
                <SelectContent>
                  {foldersToList.map((folder) => (
                    <SelectItem key={folder} value={folder}>
                      {folder}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <p className="text-sm text-gray-500">
                Wskaż folder z tymi samymi zdjęciami co zbiór testowy, ale zaatakowanymi lokalnie przed
                przesłaniem. Model zostanie oceniony na obu zbiorach, aby porównać dokładność przed i po ataku.
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
