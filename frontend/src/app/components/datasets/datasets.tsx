import { useMemo, useState } from "react";
import { Button } from "../ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../ui/card";
import { Loader2, Plus, Database, Download, Trash2, Search } from "lucide-react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "../ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "../ui/alert-dialog";
import { Badge } from "../ui/badge";
import { Input } from "../ui/input";
import { NewDatasetForm } from "./new-dataset-form";
import { apiFetch, ApiError } from "../../lib/api";
import { usePolledResource } from "../../hooks/usePolledResource";
import { PaginationControls } from "../pagination-controls";

const PAGE_SIZE = 9;

interface Dataset {
  datasetId: string;
  name: string;
  splitMethod: string | null;
  isAttacked?: boolean;
  status?: "processing" | "ready" | "failed";
  error?: string | null;
}

export function Datasets() {
  const { data, setData, isLoading, reload } = usePolledResource<Dataset[]>("/api/datasets", {
    intervalMs: 5000,
    errorMessage: "Nie udało się pobrać listy datasetów.",
  });
  const datasets = data ?? [];
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [datasetToDelete, setDatasetToDelete] = useState<Dataset | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [currentPage, setCurrentPage] = useState(1);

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

  const handleDatasetCreated = () => {
    setIsDialogOpen(false);
    reload();
  };

  const confirmDelete = async () => {
    if (!datasetToDelete) return;
    const dataset = datasetToDelete;
    setDatasetToDelete(null);
    try {
      await apiFetch(`/api/datasets/${dataset.datasetId}`, { method: "DELETE" });
      setData((prev) => (prev ?? []).filter((d) => d.datasetId !== dataset.datasetId));
      toast.success(`Dataset "${dataset.name}" został usunięty.`);
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        toast.error("Nie można usunąć — dataset jest używany przez zadanie w kolejce lub w trakcie wykonywania.");
      } else {
        toast.error("Nie udało się usunąć datasetu.");
      }
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Datasety</h2>
          <p className="text-gray-500">Zarządzaj swoimi zbiorami danych</p>
        </div>
        <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
          <DialogTrigger asChild>
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              Dodaj Dataset
            </Button>
          </DialogTrigger>
          <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle>Dodaj nowy dataset</DialogTitle>
            </DialogHeader>
            <NewDatasetForm onSuccess={handleDatasetCreated} />
          </DialogContent>
        </Dialog>
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-400" />
        <Input
          placeholder="Szukaj datasetu po nazwie..."
          value={searchQuery}
          onChange={(e) => handleSearchChange(e.target.value)}
          className="pl-8"
        />
      </div>

      {isLoading ? (
        <div className="flex justify-center p-12">
          <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
        </div>
      ) : filteredDatasets.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center p-12 text-center text-gray-500">
            <Database className="h-12 w-12 mb-4 text-gray-400" />
            <p className="text-lg font-medium">
              {datasets.length === 0 ? "Brak datasetów" : "Brak wyników dla podanej frazy"}
            </p>
            <p>
              {datasets.length === 0
                ? "Kliknij w przycisk powyżej, aby dodać swój pierwszy dataset."
                : "Spróbuj zmienić kryteria wyszukiwania."}
            </p>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {paginatedDatasets.map((dataset) => (
              <Card key={dataset.datasetId}>
                <CardHeader>
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle>{dataset.name}</CardTitle>
                    <div className="flex items-center gap-1">
                      {dataset.isAttacked ? (
                        <Badge variant="destructive">Zaatakowany</Badge>
                      ) : (
                        <Badge variant="secondary">Oryginalny</Badge>
                      )}
                      {dataset.status === "processing" && <Badge variant="outline">Przetwarzanie...</Badge>}
                      {dataset.status === "failed" && <Badge variant="destructive">Błąd przetwarzania</Badge>}
                    </div>
                  </div>
                  <CardDescription>ID: {dataset.datasetId.slice(0, 8)}...</CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-sm">
                    {dataset.isAttacked
                      ? "Podział: ręczny (train/val/test/attacked_test)"
                      : `Metoda podziału: ${dataset.splitMethod}`}
                  </p>
                  {dataset.status === "failed" && (
                    <p className="text-sm text-red-600 mt-2">
                      {dataset.error || "Przetwarzanie datasetu nie powiodło się."}
                    </p>
                  )}
                  <div className="mt-4 flex items-center space-x-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={dataset.status === "processing" || dataset.status === "failed"}
                      onClick={async () => {
                        try {
                          const res = await apiFetch(`/api/datasets/${dataset.datasetId}/mapping`);
                          const blob = await res.blob();
                          const url = window.URL.createObjectURL(blob);
                          const a = document.createElement("a");
                          a.href = url;
                          a.download = `${dataset.datasetId}_mapping.csv`;
                          document.body.appendChild(a);
                          a.click();
                          a.remove();
                          window.URL.revokeObjectURL(url);
                        } catch {
                          toast.error("Nie udało się pobrać pliku mapping.");
                        }
                      }}
                    >
                      <Download className="mr-2 h-4 w-4" />
                      Pobierz mapping
                    </Button>
                    <Button variant="outline" size="sm" onClick={() => setDatasetToDelete(dataset)}>
                      <Trash2 className="mr-2 h-4 w-4" />
                      Usuń
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
          <PaginationControls currentPage={currentPage} totalPages={totalPages} onPageChange={setCurrentPage} />
        </>
      )}

      <AlertDialog open={!!datasetToDelete} onOpenChange={(open) => !open && setDatasetToDelete(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Usunąć dataset?</AlertDialogTitle>
            <AlertDialogDescription>
              Czy na pewno chcesz usunąć dataset "{datasetToDelete?.name}"? Tej operacji nie można cofnąć.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Anuluj</AlertDialogCancel>
            <AlertDialogAction onClick={confirmDelete}>Usuń</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}