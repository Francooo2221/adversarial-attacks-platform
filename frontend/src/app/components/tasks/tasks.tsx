import { useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "../ui/card";
import { Badge } from "../ui/badge";
import { Progress } from "../ui/progress";
import { Button } from "../ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "../ui/dialog";
import { Input } from "../ui/input";
import { Clock, CheckCircle, AlertCircle, Loader2, FileText, Eye, Download, Trash2, XCircle, Ban, Search } from "lucide-react";
import { toast } from "sonner";
import { apiFetch, ApiError } from "../../lib/api";
import { usePolledResource } from "../../hooks/usePolledResource";
import { PaginationControls } from "../pagination-controls";
import { ATTACK_TYPES, TRAINING_MODE_LABELS } from "../new-analysis/constants";

const PAGE_SIZE = 6;

interface Task {
  id: string;
  name: string;
  model: string;
  attack: string | null;
  attackParams?: Record<string, number> | null;
  attackType: string;
  datasetPath: string;
  splitMethod: string;
  status: "running" | "completed" | "failed" | "queued" | "cancelled";
  progress: number;
  startTime: string;
  endTime?: string;
  imagesProcessed?: number;
  totalImages?: number;
  accuracy?: number;
  cleanAccuracy?: number;
  robustAccuracy?: number;
  attackSuccessRate?: number;
  error?: string;
  trainModel?: boolean;
  trainingMode?: string | null;
  epochs?: number;
  learningRate?: number;
  phase?: string;
  epoch?: number;
  totalEpochs?: number;
  loss?: number;
  finalLoss?: number;
  trainingDurationSeconds?: number;
  trainedModelName?: string;
}

function attackParamEntries(task: Task) {
  const specs = ATTACK_TYPES.find((attack) => attack.id === task.attack)?.params ?? [];
  return Object.entries(task.attackParams ?? {}).map(([key, value]) => ({
    key,
    label: specs.find((spec) => spec.key === key)?.label ?? key,
    value,
  }));
}

export function Tasks() {
  const [selectedTask, setSelectedTask] = useState<Task | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const { data, setData, isLoading, reload } = usePolledResource<Task[]>("/api/tasks", {
    intervalMs: 4000,
    errorMessage: "Nie udało się pobrać zadań.",
  });

  const tasks = useMemo(() => {
    const sorted = [...(data ?? [])].sort(
      (a, b) => new Date(b.startTime).getTime() - new Date(a.startTime).getTime()
    );
    const query = searchQuery.trim().toLowerCase();
    if (!query) return sorted;
    return sorted.filter(
      (task) => task.name.toLowerCase().includes(query) || task.model.toLowerCase().includes(query)
    );
  }, [data, searchQuery]);

  const totalPages = Math.max(1, Math.ceil(tasks.length / PAGE_SIZE));
  const paginatedTasks = useMemo(() => {
    const start = (currentPage - 1) * PAGE_SIZE;
    return tasks.slice(start, start + PAGE_SIZE);
  }, [tasks, currentPage]);

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  };

  const handleDelete = async (task: Task) => {
    try {
      await apiFetch(`/api/tasks/${task.id}`, { method: "DELETE" });
      setData((prev) => (prev ?? []).filter((t) => t.id !== task.id));
      toast.success(`Zadanie "${task.name}" zostało usunięte.`);
    } catch {
      toast.error("Nie udało się usunąć zadania.");
    }
  };

  const handleCancel = async (task: Task) => {
    try {
      await apiFetch(`/api/tasks/${task.id}/cancel`, { method: "POST" });
      toast.success(`Anulowanie zadania "${task.name}" zostało zlecone.`);
      await reload();
    } catch {
      toast.error("Nie udało się anulować zadania.");
    }
  };

  const handleGenerateReport = async (task: Task) => {
    try {
      await apiFetch(`/api/tasks/${task.id}/report/generate`, { method: "POST" });
      const response = await apiFetch(`/api/tasks/${task.id}/report`);
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `raport_${task.id}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      toast.success(`Raport dla zadania "${task.name}" został pobrany`);
    } catch (error) {
      toast.error(error instanceof ApiError && error.detail ? error.detail : "Nie udało się pobrać raportu.");
    }
  };

  const formatDateTime = (value?: string) => {
    if (!value) return "";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleString("pl-PL", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  };

  const getStatusBadge = (status: Task["status"]) => {
    switch (status) {
      case "running":
        return (
          <Badge className="bg-blue-100 text-blue-700 hover:bg-blue-100">
            <Loader2 className="mr-1 h-3 w-3 animate-spin" />
            W trakcie
          </Badge>
        );
      case "completed":
        return (
          <Badge className="bg-green-100 text-green-700 hover:bg-green-100">
            <CheckCircle className="mr-1 h-3 w-3" />
            Zakończone
          </Badge>
        );
      case "failed":
        return (
          <Badge className="bg-red-100 text-red-700 hover:bg-red-100">
            <AlertCircle className="mr-1 h-3 w-3" />
            Błąd
          </Badge>
        );
      case "queued":
        return (
          <Badge className="bg-gray-100 text-gray-700 hover:bg-gray-100">
            <Clock className="mr-1 h-3 w-3" />
            W kolejce
          </Badge>
        );
      case "cancelled":
        return (
          <Badge className="bg-orange-100 text-orange-700 hover:bg-orange-100">
            <Ban className="mr-1 h-3 w-3" />
            Anulowane
          </Badge>
        );
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold text-gray-900">Zadania</h2>
        <p className="text-gray-600 mt-1">
          Monitoruj postęp aktualnie wykonywanych analiz
        </p>
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-400" />
        <Input
          placeholder="Szukaj zadania po nazwie lub modelu..."
          value={searchQuery}
          onChange={(e) => handleSearchChange(e.target.value)}
          className="pl-8"
        />
      </div>

      {isLoading && (
        <Card>
          <CardContent className="py-12 text-center">
            <p className="text-gray-500">Ladowanie zadan...</p>
          </CardContent>
        </Card>
      )}

      {!isLoading && (
        <div className="grid gap-4">
          {paginatedTasks.map((task) => (
            <Card key={task.id}>
              <CardHeader>
                <div className="flex items-start justify-between">
                  <div className="space-y-1">
                    <CardTitle className="text-lg">{task.name}</CardTitle>
                    <div className="flex items-center gap-4 text-sm text-gray-600">
                      <span>Model: <span className="font-medium">{task.model}</span></span>
                      <span>•</span>
                      <span>Atak: <span className="font-medium">{task.attack ?? "Brak (dataset już zaatakowany)"}</span></span>
                    </div>
                    {attackParamEntries(task).length > 0 && (
                      <p className="text-xs text-gray-500">
                        Parametry ataku: {attackParamEntries(task).map((param) => `${param.label}: ${param.value}`).join(" · ")}
                      </p>
                    )}
                  </div>
                  {getStatusBadge(task.status)}
                </div>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {task.status === "running" && task.phase === "TRAINING" && (
                    <div className="space-y-2">
                      <div className="flex justify-between text-sm">
                        <span className="text-gray-600">Trening - epoka {task.epoch}/{task.totalEpochs}</span>
                        <span className="font-medium">{task.progress}% trening</span>
                      </div>
                      <Progress value={task.progress} />
                      {task.loss !== undefined && (
                        <p className="text-sm text-gray-600">Aktualny loss: {task.loss}</p>
                      )}
                    </div>
                  )}

                  {task.status === "running" && task.phase !== "TRAINING" && (
                    <div className="space-y-2">
                      <div className="flex justify-between text-sm">
                        <span className="text-gray-600">Postęp</span>
                        <span className="font-medium">{task.progress}% ewaluacja</span>
                      </div>
                      <Progress value={task.progress} />
                      {task.imagesProcessed !== undefined && task.totalImages !== undefined && (
                        <p className="text-sm text-gray-600">
                          Przetworzono: {task.imagesProcessed} / {task.totalImages} zdjęć
                        </p>
                      )}
                    </div>
                  )}

                  {task.status === "completed" && task.progress === 100 && (
                    <div className="space-y-2">
                      <Progress value={100} />
                      {task.accuracy !== undefined && (
                        <div className="grid grid-cols-2 gap-4 mt-3">
                          {task.cleanAccuracy !== undefined ? (
                            <div className="p-3 bg-green-50 rounded-md">
                              <p className="text-xs text-green-600">Dokładność przed atakiem</p>
                              <p className="text-lg font-semibold text-green-700">{task.cleanAccuracy}%</p>
                            </div>
                          ) : (
                            <div className="p-3 bg-green-50 rounded-md">
                              <p className="text-xs text-green-600">Dokładność modelu</p>
                              <p className="text-lg font-semibold text-green-700">{task.accuracy}%</p>
                            </div>
                          )}
                          {task.robustAccuracy !== undefined && (
                            <div className="p-3 bg-amber-50 rounded-md">
                              <p className="text-xs text-amber-600">Dokładność po ataku</p>
                              <p className="text-lg font-semibold text-amber-700">{task.robustAccuracy}%</p>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )}

                  {task.status === "failed" && (
                    <div className="space-y-2">
                      <div className="flex justify-between text-sm">
                        <span className="text-gray-600">Postęp przed błędem</span>
                        <span className="font-medium">{task.progress}%</span>
                      </div>
                      <Progress value={task.progress} className="bg-red-100" />
                      <p className="text-sm text-red-600 mt-2">
                        {task.error || "Wystąpił błąd podczas przetwarzania danych"}
                      </p>
                    </div>
                  )}

                  <div className="flex justify-between items-center text-sm text-gray-600 pt-2 border-t mt-4">
                    <span>Rozpoczęto: {formatDateTime(task.startTime)}</span>
                    {task.endTime && <span>Zakończono: {formatDateTime(task.endTime)}</span>}
                  </div>

                  <div className="flex gap-2 pt-3">
                    <Dialog>
                      <DialogTrigger asChild>
                        <Button variant="outline" size="sm" onClick={() => setSelectedTask(task)}>
                          <Eye className="mr-2 h-4 w-4" />
                          Zobacz szczegóły
                        </Button>
                      </DialogTrigger>
                      <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto">
                        <DialogHeader>
                          <DialogTitle>{task.name}</DialogTitle>
                          <DialogDescription>
                            Szczegóły zadania analizy ataku adwersarialnego
                          </DialogDescription>
                        </DialogHeader>
                        <div className="space-y-4 py-4">
                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <p className="text-sm font-medium text-gray-500">Model</p>
                              <p className="text-sm font-semibold">{task.model}</p>
                            </div>
                            <div>
                              <p className="text-sm font-medium text-gray-500">Typ ataku</p>
                              <p className="text-sm font-semibold">{task.attack ? `${task.attack} (${task.attackType})` : task.attackType}</p>
                            </div>
                            <div>
                              <p className="text-sm font-medium text-gray-500">Status</p>
                              <p className="text-sm font-semibold">{getStatusBadge(task.status)}</p>
                            </div>
                            <div>
                              <p className="text-sm font-medium text-gray-500">Postęp</p>
                              <p className="text-sm font-semibold">{task.progress}%</p>
                            </div>
                          </div>

                          <div className="border-t pt-4">
                            <p className="text-sm font-medium text-gray-500 mb-2">Ścieżka do danych</p>
                            <p className="text-sm font-mono bg-gray-100 p-2 rounded">{task.datasetPath}</p>
                          </div>

                          <div className="border-t pt-4">
                            <p className="text-sm font-medium text-gray-500 mb-2">Metoda podziału danych</p>
                            <p className="text-sm">{task.splitMethod}</p>
                          </div>

                          {attackParamEntries(task).length > 0 && (
                            <div className="border-t pt-4">
                              <p className="text-sm font-medium text-gray-500 mb-2">Parametry ataku</p>
                              <div className="grid grid-cols-2 gap-4 text-sm">
                                {attackParamEntries(task).map((param) => (
                                  <div key={param.key}>
                                    <p className="text-gray-500">{param.label}</p>
                                    <p className="font-medium">{param.value}</p>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {task.trainModel && (
                            <div className="border-t pt-4">
                              <p className="text-sm font-medium text-gray-500 mb-2">Parametry treningu</p>
                              <div className="grid grid-cols-2 gap-4 text-sm">
                                {task.trainingMode && (
                                  <div>
                                    <p className="text-gray-500">Tryb treningu</p>
                                    <p className="font-medium">{TRAINING_MODE_LABELS[task.trainingMode]}</p>
                                  </div>
                                )}
                                <div>
                                  <p className="text-gray-500">Liczba epok</p>
                                  <p className="font-medium">{task.epochs}</p>
                                </div>
                                <div>
                                  <p className="text-gray-500">Learning rate</p>
                                  <p className="font-medium">{task.learningRate}</p>
                                </div>
                                {task.finalLoss !== undefined && (
                                  <div>
                                    <p className="text-gray-500">Finalny loss</p>
                                    <p className="font-medium">{task.finalLoss}</p>
                                  </div>
                                )}
                                {task.trainingDurationSeconds !== undefined && (
                                  <div>
                                    <p className="text-gray-500">Czas treningu</p>
                                    <p className="font-medium">{task.trainingDurationSeconds} s</p>
                                  </div>
                                )}
                              </div>
                            </div>
                          )}

                          {task.imagesProcessed !== undefined && task.totalImages !== undefined && (
                            <div className="border-t pt-4">
                              <p className="text-sm font-medium text-gray-500 mb-2">Przetwarzanie obrazów</p>
                              <p className="text-sm">{task.imagesProcessed} / {task.totalImages} zdjęć</p>
                              <Progress value={(task.imagesProcessed / task.totalImages) * 100} className="mt-2" />
                            </div>
                          )}

                          {task.accuracy !== undefined && (
                            <div className="border-t pt-4">
                              <p className="text-sm font-medium text-gray-500 mb-3">Wyniki</p>
                              <div className="grid grid-cols-2 gap-4">
                                {task.cleanAccuracy !== undefined ? (
                                  <div className="p-4 bg-green-50 rounded-lg">
                                    <p className="text-sm text-green-600">Dokładność przed atakiem</p>
                                    <p className="text-2xl font-bold text-green-700">{task.cleanAccuracy}%</p>
                                  </div>
                                ) : (
                                  <div className="p-4 bg-green-50 rounded-lg">
                                    <p className="text-sm text-green-600">Dokładność modelu</p>
                                    <p className="text-2xl font-bold text-green-700">{task.accuracy}%</p>
                                  </div>
                                )}
                                {task.robustAccuracy !== undefined && (
                                  <div className="p-4 bg-amber-50 rounded-lg">
                                    <p className="text-sm text-amber-600">Dokładność po ataku</p>
                                    <p className="text-2xl font-bold text-amber-700">{task.robustAccuracy}%</p>
                                  </div>
                                )}
                              </div>
                            </div>
                          )}

                          <div className="border-t pt-4">
                            <div className="grid grid-cols-2 gap-4 text-sm">
                              <div>
                                <p className="text-gray-500">Czas rozpoczęcia</p>
                                <p className="font-medium">{formatDateTime(task.startTime)}</p>
                              </div>
                              {task.endTime && (
                                <div>
                                  <p className="text-gray-500">Czas zakończenia</p>
                                  <p className="font-medium">{formatDateTime(task.endTime)}</p>
                                </div>
                              )}
                            </div>
                          </div>
                        </div>
                      </DialogContent>
                    </Dialog>

                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleGenerateReport(task)}
                      disabled={task.status !== "completed"}
                    >
                      <Download className="mr-2 h-4 w-4" />
                      Generuj raport
                    </Button>

                    {(task.status === "running" || task.status === "queued") && (
                      <Button
                        variant="outline"
                        size="sm"
                        className="text-orange-600 hover:text-orange-700"
                        onClick={() => handleCancel(task)}
                      >
                        <XCircle className="mr-2 h-4 w-4" />
                        Zakończ
                      </Button>
                    )}

                    {(task.status === "completed" || task.status === "failed" || task.status === "cancelled") && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleDelete(task)}
                      >
                        <Trash2 className="mr-2 h-4 w-4" />
                        Usuń
                      </Button>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {!isLoading && tasks.length > 0 && (
        <PaginationControls currentPage={currentPage} totalPages={totalPages} onPageChange={setCurrentPage} />
      )}

      {!isLoading && tasks.length === 0 && (
        <Card>
          <CardContent className="py-12 text-center">
            <p className="text-gray-500">Brak zadań do wyświetlenia</p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}