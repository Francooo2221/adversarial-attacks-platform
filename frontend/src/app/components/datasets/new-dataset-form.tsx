import { useState } from "react";
import { Button } from "../ui/button";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { makeZip, predictLength } from "client-zip";
import { UploadDatasetStep } from "./upload-dataset";
import { SplitDataset } from "./split-dataset";
import { SplitMethod } from "../../types";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { Checkbox } from "../ui/checkbox";
import { apiFetch, apiFetchJson, ApiError, getApiBaseUrl } from "../../lib/api";

const CHUNK_SIZE = 1024 * 1024 * 5;
const MAX_DATASET_CHUNKS = 2000;

type UploadResult = { status?: string; error?: string };
type ZipMetadata = { name: string; size: number };

async function* zipInputs(files: File[]) {
  for (const file of files) {
    yield {
      name: file.webkitRelativePath || file.name,
      input: new Uint8Array(await file.arrayBuffer()),
      lastModified: file.lastModified,
    };
  }
}

interface NewDatasetFormProps {
  onSuccess: () => void;
}

export function NewDatasetForm({ onSuccess }: NewDatasetFormProps) {
  const [step, setStep] = useState(1);
  const [datasetName, setDatasetName] = useState("");
  const [folderPath, setFolderPath] = useState("");
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [selectedFilesCount, setSelectedFilesCount] = useState(0);
  const [subfolders, setSubfolders] = useState<string[]>([]);
  const [splitMethod, setSplitMethod] = useState<SplitMethod>("auto");
  const [isAttacked, setIsAttacked] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);

  const [trainRatio, setTrainRatio] = useState(70);
  const [valRatio, setValRatio] = useState(15);
  const [testRatio, setTestRatio] = useState(15);
  const [manualTrainFolder, setManualTrainFolder] = useState("");
  const [manualValFolder, setManualValFolder] = useState("");
  const [manualTestFolder, setManualTestFolder] = useState("");
  const [manualAttackedTestFolder, setManualAttackedTestFolder] = useState("");

  const uploadChunk = async (chunk: Blob, chunkIndex: number, totalChunks: number, fileName: string, uploadId: string) => {
    const formData = new FormData();
    formData.append("chunkIndex", chunkIndex.toString());
    formData.append("totalChunks", totalChunks.toString());
    formData.append("uploadId", uploadId);
    formData.append("fileName", fileName);
    formData.append("chunk", chunk);

    const response = await fetch(`${getApiBaseUrl()}/api/upload`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(body?.detail || `Błąd podczas wysyłania części pliku (HTTP ${response.status}).`);
    }
    return (await response.json()) as UploadResult;
  };

  const uploadZipStream = async (files: File[], totalChunks: number, fileName: string, uploadId: string) => {
    const reader = makeZip(zipInputs(files)).getReader();
    const buffer = new Uint8Array(CHUNK_SIZE);
    let buffered = 0;
    let chunkIndex = 0;
    let lastResult: UploadResult | null = null;

    const flush = async () => {
      lastResult = await uploadChunk(new Blob([buffer.subarray(0, buffered)]), chunkIndex, totalChunks, fileName, uploadId);
      chunkIndex++;
      buffered = 0;
      setUploadProgress(Math.round((chunkIndex / totalChunks) * 100));
    };

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        let offset = 0;
        while (offset < value.length) {
          const take = Math.min(CHUNK_SIZE - buffered, value.length - offset);
          buffer.set(value.subarray(offset, offset + take), buffered);
          buffered += take;
          offset += take;
          if (buffered === CHUNK_SIZE) await flush();
        }
      }
      if (buffered > 0) await flush();
    } catch (error) {
      await reader.cancel().catch(() => undefined);
      throw error;
    }

    if (chunkIndex !== totalChunks) {
      throw new Error("Rozmiar wygenerowanego archiwum ZIP nie zgadza się z przewidywanym.");
    }
    return lastResult as UploadResult | null;
  };

  const handleSubmit = async () => {
    if (selectedFiles.length === 0) {
      toast.error("Brak plików do wysłania.");
      return;
    }

    const metadata: ZipMetadata[] = selectedFiles.map((file) => ({
      name: file.webkitRelativePath || file.name,
      size: file.size,
    }));
    const totalChunks = Math.ceil(Number(predictLength(metadata)) / CHUNK_SIZE);
    if (totalChunks > MAX_DATASET_CHUNKS) {
      toast.error(`Dataset jest za duży. Maksymalny rozmiar to ${(MAX_DATASET_CHUNKS * CHUNK_SIZE / 1024 ** 3).toFixed(1)} GB.`);
      return;
    }

    let datasetId: string | null = null;
    try {
      setIsProcessing(true);

      const splitConfig = isAttacked
        ? { manualTrainFolder, manualValFolder, manualTestFolder, manualAttackedTestFolder }
        : splitMethod === "auto"
          ? { trainRatio, valRatio, testRatio }
          : { manualTrainFolder, manualValFolder, manualTestFolder };

      const newDataset = {
        name: datasetName || `Dataset_${Date.now()}`,
        splitMethod: isAttacked ? "manual" : splitMethod,
        splitConfig: splitConfig,
        isAttacked: isAttacked
      };

      toast.info("Inicjalizacja datasetu...");
      ({ datasetId } = await apiFetchJson<{ datasetId: string }>("/api/datasets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newDataset),
      }));

      toast.info("Wysyłanie danych...");
      const result = await uploadZipStream(selectedFiles, totalChunks, `${folderPath}.zip`, datasetId);

      if (result?.status === "failed") {
        toast.error(result.error || "Przetwarzanie datasetu nie powiodło się.");
      } else {
        toast.success("Dataset dodany pomyślnie!");
      }
      onSuccess();

    } catch (error) {
      console.error(error);
      const fallback = "Wystąpił błąd podczas procesowania.";
      const message = error instanceof ApiError ? error.detail || fallback : error instanceof Error && error.message ? error.message : fallback;
      toast.error(message);
      if (datasetId) {
        await apiFetch(`/api/datasets/${datasetId}/abort`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ error: message }),
        }).catch(() => undefined);
        onSuccess();
      }
    } finally {
      setIsProcessing(false);
      setUploadProgress(null);
    }
  };

  const totalSteps = 2;

  const canGoNext = () => {
    if (step === 1) return folderPath.trim() !== "" && datasetName.trim() !== "";
    if (step === 2) return true;
    return false;
  };

  return (
    <div className="space-y-6 mt-4">
      {step === 1 && (
        <div className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="dataset-name">Nazwa datasetu</Label>
            <Input
              id="dataset-name"
              value={datasetName}
              onChange={(e) => setDatasetName(e.target.value)}
              placeholder="np. Nowy dataset XYZ"
            />
          </div>
          <UploadDatasetStep
            folderPath={folderPath}
            selectedFilesCount={selectedFilesCount}
            onFolderPathChange={setFolderPath}
            onFilesCountChange={setSelectedFilesCount}
            onFilesSelected={setSelectedFiles}
            onSubfoldersChange={setSubfolders}
          />
          <div className="flex items-start space-x-3 p-4 border rounded-lg bg-amber-50">
            <Checkbox
              id="is-attacked"
              checked={isAttacked}
              onCheckedChange={(checked) => {
                const attacked = checked === true;
                setIsAttacked(attacked);
                if (attacked) setSplitMethod("manual");
                setStep(1);
              }}
              className="mt-1"
            />
            <Label htmlFor="is-attacked" className="cursor-pointer">
              <div className="font-medium">Ten dataset jest już zaatakowany</div>
              <div className="text-sm text-gray-500 mt-1">
                Zaznacz, jeżeli przesyłany zbiór zdjęć zawiera zbiór testowy zaatakowany lokalnie przez
                Ciebie (nie w aplikacji). Podział będzie ręczny - oprócz folderów treningowego, walidacyjnego
                i testowego wskażesz też folder ze zaatakowanymi zdjęciami testowymi. Przy tworzeniu analizy
                dla tego datasetu będzie można wybrać model, ale nie atak - aplikacja oceni skuteczność
                modelu na zbiorze testowym przed i po ataku.
              </div>
            </Label>
          </div>
        </div>
      )}

      {step === 2 && (
        <SplitDataset
          splitMethod={splitMethod}
          onSplitMethodChange={setSplitMethod}
          availableFolders={subfolders.length > 0 ? subfolders : undefined}
          isAttacked={isAttacked}
          trainRatio={trainRatio}
          valRatio={valRatio}
          testRatio={testRatio}
          onTrainRatioChange={setTrainRatio}
          onValRatioChange={setValRatio}
          onTestRatioChange={setTestRatio}
          manualTrainFolder={manualTrainFolder}
          manualValFolder={manualValFolder}
          manualTestFolder={manualTestFolder}
          onManualTrainFolderChange={setManualTrainFolder}
          onManualValFolderChange={setManualValFolder}
          onManualTestFolderChange={setManualTestFolder}
          manualAttackedTestFolder={manualAttackedTestFolder}
          onManualAttackedTestFolderChange={setManualAttackedTestFolder}
        />
      )}

      <div className="flex justify-between pt-6 border-t border-gray-100">
        <Button
          variant="outline"
          onClick={() => setStep(step - 1)}
          disabled={step === 1 || isProcessing}
        >
          Wstecz
        </Button>

        {step < totalSteps ? (
          <Button onClick={() => setStep(step + 1)} disabled={!canGoNext() || isProcessing}>
            Dalej
          </Button>
        ) : (
          <Button onClick={handleSubmit} disabled={isProcessing}>
            {isProcessing ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                {uploadProgress !== null ? `Wysyłanie... ${uploadProgress}%` : "Przetwarzanie..."}
              </>
            ) : (
              "Zakończ"
            )}
          </Button>
        )}
      </div>
    </div>
  );
}