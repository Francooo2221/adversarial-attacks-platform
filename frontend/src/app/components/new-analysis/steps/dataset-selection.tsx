import { useEffect, useMemo, useState } from "react";
import { Loader2, Database, Search } from "lucide-react";
import { toast } from "sonner";
import { Label } from "../../ui/label";
import { RadioGroup, RadioGroupItem } from "../../ui/radio-group";
import { Badge } from "../../ui/badge";
import { Input } from "../../ui/input";
import { apiFetchJson } from "../../../lib/api";
import { PaginationControls } from "../../pagination-controls";

const PAGE_SIZE = 6;

interface Dataset {
  datasetId: string;
  name: string;
  splitMethod: string | null;
  isAttacked?: boolean;
  status?: "processing" | "ready" | "failed";
  error?: string | null;
}

interface Step1SelectDatasetProps {
  selectedDatasetId: string;
  onDatasetChange: (id: string, isAttacked: boolean) => void;
}

export function SelectDataset({
  selectedDatasetId,
  onDatasetChange,
}: Step1SelectDatasetProps) {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [currentPage, setCurrentPage] = useState(1);

  useEffect(() => {
    const fetchDatasets = async () => {
      try {
        const data = await apiFetchJson<Dataset[]>("/api/datasets");
        setDatasets(data);
      } catch {
        toast.error("Nie udało się pobrać listy datasetów.");
      } finally {
        setIsLoading(false);
      }
    };

    fetchDatasets();
  }, []);

  const filteredDatasets = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return datasets;
    return datasets.filter((dataset) => dataset.name.toLowerCase().includes(query));
  }, [datasets, searchQuery]);

  const totalPages = Math.max(1, Math.ceil(filteredDatasets.length / PAGE_SIZE));
  const paginatedDatasets = useMemo(() => {
    const start = (currentPage - 1) * PAGE_SIZE;
    return filteredDatasets.slice(start, start + PAGE_SIZE);
  }, [filteredDatasets, currentPage]);

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  };

  if (isLoading) {
    return (
      <div className="flex justify-center p-12">
        <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
      </div>
    );
  }

  if (datasets.length === 0) {
    return (
      <div className="text-center p-8 border-2 border-dashed border-gray-300 rounded-lg">
        <Database className="mx-auto h-12 w-12 text-gray-400" />
        <p className="mt-4 text-gray-500">Brak dostępnych datasetów. Przejdź do zakładki Datasety, aby dodać nowy zbiór danych.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <Label>Dostępne datasety</Label>
      <div className="relative max-w-sm">
        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-400" />
        <Input
          placeholder="Szukaj datasetu po nazwie..."
          value={searchQuery}
          onChange={(e) => handleSearchChange(e.target.value)}
          className="pl-8"
        />
      </div>
      <RadioGroup
        value={selectedDatasetId}
        onValueChange={(id) => {
          const dataset = datasets.find((d) => d.datasetId === id);
          onDatasetChange(id, dataset?.isAttacked ?? false);
        }}
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {paginatedDatasets.map((dataset) => {
            const isUnavailable = dataset.status === "processing" || dataset.status === "failed";
            return (
              <div key={dataset.datasetId}>
                <RadioGroupItem
                  value={dataset.datasetId}
                  id={dataset.datasetId}
                  disabled={isUnavailable}
                  className="peer sr-only"
                />
                <Label
                  htmlFor={dataset.datasetId}
                  className={
                    isUnavailable
                      ? "flex flex-col items-center justify-between rounded-md border-2 border-muted bg-popover p-4 opacity-50 cursor-not-allowed"
                      : "flex flex-col items-center justify-between rounded-md border-2 border-muted bg-popover p-4 hover:bg-accent hover:text-accent-foreground peer-data-[state=checked]:border-blue-600 peer-data-[state=checked]:bg-blue-50 [&:has([data-state=checked])]:border-primary"
                  }
                >
                  <Database className="mb-3 h-6 w-6" />
                  <span className="font-semibold">{dataset.name}</span>
                  {dataset.isAttacked ? (
                    <Badge variant="destructive" className="mt-1">Zaatakowany</Badge>
                  ) : (
                    <Badge variant="secondary" className="mt-1">Oryginalny</Badge>
                  )}
                  {dataset.status === "processing" && (
                    <Badge variant="outline" className="mt-1">Przetwarzanie...</Badge>
                  )}
                  {dataset.status === "failed" && (
                    <Badge variant="destructive" className="mt-1">Błąd przetwarzania</Badge>
                  )}
                  <span className="text-sm font-normal text-gray-500 mt-1">
                    ID: {dataset.datasetId.slice(0, 8)}...
                  </span>
                  <span className="text-xs font-normal text-gray-400 mt-1">
                    {dataset.isAttacked ? "Podział: ręczny (z attacked_test)" : `Metoda podziału: ${dataset.splitMethod}`}
                  </span>
                </Label>
              </div>
            );
          })}
        </div>
      </RadioGroup>
      {filteredDatasets.length === 0 && (
        <p className="text-center text-sm text-gray-500 py-4">Brak wyników dla podanej frazy.</p>
      )}
      <PaginationControls currentPage={currentPage} totalPages={totalPages} onPageChange={setCurrentPage} />
    </div>
  );
}