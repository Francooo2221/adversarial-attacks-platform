import { ChangeEvent, useEffect, useRef } from "react";
import { Folder } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { DatasetProps } from "../new-analysis/types";

export function UploadDatasetStep({
  folderPath,
  selectedFilesCount,
  onFolderPathChange,
  onFilesCountChange,
  onFilesSelected,
  onSubfoldersChange,
}: DatasetProps) {
  const folderInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!folderInputRef.current) return;
    folderInputRef.current.setAttribute("webkitdirectory", "");
    folderInputRef.current.setAttribute("directory", "");
  }, []);

  const handleFolderSelect = () => {
    folderInputRef.current?.click();
  };

  const handleFolderInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const files = event.target.files;

    if (!files || files.length === 0) return;

    const fileList = Array.from(files);
    const folderName = fileList[0].webkitRelativePath?.split("/")[0] ?? "dataset";
    onFolderPathChange(folderName);
    onFilesCountChange(fileList.length);
    onFilesSelected(fileList);

    if (onSubfoldersChange) {
      const subfolders = new Set<string>();
      fileList.forEach(file => {
        const pathParts = file.webkitRelativePath?.split("/");
        if (pathParts && pathParts.length > 2) {
          subfolders.add(pathParts[1]);
        }
      });
      const detectedFolders = Array.from(subfolders);
      console.log("Wykryte podfoldery:", detectedFolders); 
      onSubfoldersChange(detectedFolders);
    }

    toast.success(`Folder wybrany. Znaleziono ${fileList.length} plików.`);
  };

  return (
    <div className="space-y-4">
      <input
        ref={folderInputRef}
        type="file"
        multiple
        className="hidden"
        onChange={handleFolderInputChange}
      />

      <div className="space-y-2">
        <Label htmlFor="dataset-path">Ścieżka do folderu ze zdjęciami</Label>
        <Input
          id="dataset-path"
          value={folderPath}
          onChange={(event) => onFolderPathChange(event.target.value)}
          placeholder="Wybierz folder przyciskiem poniżej..."
        />
        <p className="text-sm text-gray-500">
          Struktura folderów zostanie zachowana wewnątrz przesyłanego archiwum ZIP.
        </p>
      </div>

      <div className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center">
        <Folder className="mx-auto h-12 w-12 text-gray-400" />
        <div className="mt-4">
          <Button onClick={handleFolderSelect}>
            <Folder className="mr-2 h-4 w-4" />
            Wybierz folder na komputerze
          </Button>
        </div>
        {folderPath && (
          <div className="mt-4 p-3 bg-blue-50 rounded-md">
            <p className="text-sm text-blue-700 font-mono">{folderPath}</p>
            {selectedFilesCount > 0 && (
              <p className="text-xs text-blue-600 mt-1">Wykryte pliki: {selectedFilesCount}</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
