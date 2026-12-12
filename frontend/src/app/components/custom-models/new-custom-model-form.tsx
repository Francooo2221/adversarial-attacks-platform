import { useState } from "react";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { apiFetchJson, getApiBaseUrl } from "../../lib/api";

const CHUNK_SIZE = 1024 * 1024 * 5;

interface NewCustomModelFormProps {
  onSuccess: () => void;
}

export function NewCustomModelForm({ onSuccess }: NewCustomModelFormProps) {
  const [modelName, setModelName] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);

  const uploadFileInChunks = async (file: File, modelId: string, name: string) => {
    const totalChunks = Math.ceil(file.size / CHUNK_SIZE);
    for (let i = 0; i < totalChunks; i++) {
      const start = i * CHUNK_SIZE;
      const end = Math.min(start + CHUNK_SIZE, file.size);
      const chunk = file.slice(start, end);

      const formData = new FormData();
      formData.append("chunkIndex", i.toString());
      formData.append("totalChunks", totalChunks.toString());
      formData.append("modelId", modelId);
      formData.append("fileName", file.name);
      formData.append("name", name);
      formData.append("chunk", chunk);

      const response = await fetch(`${getApiBaseUrl()}/api/models/upload`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const detail = await response.json().catch(() => null);
        throw new Error(detail?.detail || "Błąd podczas wysyłania części pliku.");
      }
    }
  };

  const handleSubmit = async () => {
    if (!selectedFile) {
      toast.error("Wybierz plik modelu (.pt).");
      return;
    }
    if (!modelName.trim()) {
      toast.error("Podaj nazwę modelu.");
      return;
    }

    try {
      setIsProcessing(true);
      toast.info("Wysyłanie modelu...");

      const { modelId } = await apiFetchJson<{ modelId: string }>("/api/custom-models/init-upload", {
        method: "POST",
      });

      await uploadFileInChunks(selectedFile, modelId, modelName.trim());
      toast.success("Model dodany pomyślnie!");
      onSuccess();
    } catch (error) {
      console.error(error);
      toast.error(error instanceof Error ? error.message : "Wystąpił błąd podczas wysyłania modelu.");
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="space-y-6 mt-4">
      <div className="space-y-2">
        <Label htmlFor="model-name">Nazwa modelu</Label>
        <Input
          id="model-name"
          value={modelName}
          onChange={(e) => setModelName(e.target.value)}
          placeholder="np. Mój ResNet"
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="model-file">Plik modelu (.pt)</Label>
        <Input
          id="model-file"
          type="file"
          accept=".pt,.pth"
          onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
        />
        {selectedFile && (
          <p className="text-sm text-gray-500">Wybrano: {selectedFile.name}</p>
        )}
      </div>

      <div className="flex justify-end pt-6 border-t border-gray-100">
        <Button onClick={handleSubmit} disabled={isProcessing}>
          {isProcessing ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              Wysyłanie...
            </>
          ) : (
            "Dodaj model"
          )}
        </Button>
      </div>
    </div>
  );
}
