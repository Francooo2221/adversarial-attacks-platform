import { useMemo, useState } from "react";
import { Button } from "../ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../ui/card";
import { Loader2, Plus, Brain, Trash2, Search } from "lucide-react";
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
import { Input } from "../ui/input";
import { NewCustomModelForm } from "./new-custom-model-form";
import { apiFetch, ApiError } from "../../lib/api";
import { usePolledResource } from "../../hooks/usePolledResource";
import { PaginationControls } from "../pagination-controls";

const PAGE_SIZE = 9;

interface CustomModel {
  modelId: string;
  name: string;
  fileName: string;
  uploadedAt: string;
}

export function CustomModels() {
  const { data, setData, isLoading, reload } = usePolledResource<CustomModel[]>("/api/custom-models", {
    errorMessage: "Nie udało się pobrać listy modeli.",
  });
  const models = data ?? [];
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [modelToDelete, setModelToDelete] = useState<CustomModel | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [currentPage, setCurrentPage] = useState(1);

  const filteredModels = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return models;
    return models.filter((model) => model.name.toLowerCase().includes(query));
  }, [models, searchQuery]);

  const totalPages = Math.max(1, Math.ceil(filteredModels.length / PAGE_SIZE));
  const paginatedModels = useMemo(() => {
    const start = (currentPage - 1) * PAGE_SIZE;
    return filteredModels.slice(start, start + PAGE_SIZE);
  }, [filteredModels, currentPage]);

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  };

  const handleModelCreated = () => {
    setIsDialogOpen(false);
    reload();
  };

  const confirmDelete = async () => {
    if (!modelToDelete) return;
    const model = modelToDelete;
    setModelToDelete(null);
    try {
      await apiFetch(`/api/custom-models/${model.modelId}`, { method: "DELETE" });
      setData((prev) => (prev ?? []).filter((m) => m.modelId !== model.modelId));
      toast.success("Model usunięty.");
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        toast.error("Nie można usunąć — model jest używany przez zadanie w kolejce lub w trakcie wykonywania.");
      } else {
        toast.error("Nie udało się usunąć modelu.");
      }
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Modele</h2>
          <p className="text-gray-500">Zarządzaj swoimi wytrenowanymi modelami (.pt)</p>
        </div>
        <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
          <DialogTrigger asChild>
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              Dodaj Model
            </Button>
          </DialogTrigger>
          <DialogContent className="max-w-xl">
            <DialogHeader>
              <DialogTitle>Dodaj nowy model</DialogTitle>
            </DialogHeader>
            <NewCustomModelForm onSuccess={handleModelCreated} />
          </DialogContent>
        </Dialog>
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-400" />
        <Input
          placeholder="Szukaj modelu po nazwie..."
          value={searchQuery}
          onChange={(e) => handleSearchChange(e.target.value)}
          className="pl-8"
        />
      </div>

      {isLoading ? (
        <div className="flex justify-center p-12">
          <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
        </div>
      ) : filteredModels.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center p-12 text-center text-gray-500">
            <Brain className="h-12 w-12 mb-4 text-gray-400" />
            <p className="text-lg font-medium">
              {models.length === 0 ? "Brak modeli" : "Brak wyników dla podanej frazy"}
            </p>
            <p>
              {models.length === 0
                ? "Kliknij w przycisk powyżej, aby dodać swój pierwszy model."
                : "Spróbuj zmienić kryteria wyszukiwania."}
            </p>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {paginatedModels.map((model) => (
              <Card key={model.modelId}>
                <CardHeader>
                  <CardTitle>{model.name}</CardTitle>
                  <CardDescription>{model.fileName}</CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-gray-500">
                    Wgrano: {new Date(model.uploadedAt).toLocaleString()}
                  </p>
                  <div className="mt-4 flex items-center space-x-2">
                    <Button variant="outline" size="sm" onClick={() => setModelToDelete(model)}>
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

      <AlertDialog open={!!modelToDelete} onOpenChange={(open) => !open && setModelToDelete(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Usunąć model?</AlertDialogTitle>
            <AlertDialogDescription>
              Czy na pewno chcesz usunąć model "{modelToDelete?.name}"? Tej operacji nie można cofnąć.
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
