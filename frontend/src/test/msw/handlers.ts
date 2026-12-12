import { http, HttpResponse } from "msw";
import { API_BASE_URL } from "../../app/api/config";
import { db, UploadedChunk } from "./db";
import { catalogAttacks, catalogModels } from "./fixtures";

const api = (path: string) => `${API_BASE_URL}${path}`;

async function readChunk(request: Request, idField: string): Promise<UploadedChunk> {
  const form = await request.formData();
  const chunk = form.get("chunk") as Blob;
  return {
    chunkIndex: Number(form.get("chunkIndex")),
    totalChunks: Number(form.get("totalChunks")),
    id: String(form.get(idField)),
    fileName: String(form.get("fileName")),
    size: chunk.size,
    name: form.has("name") ? String(form.get("name")) : undefined,
    data: chunk,
  };
}

export const handlers = [
  http.get(api("/api/models"), () => HttpResponse.json({ models: catalogModels })),
  http.get(api("/api/attacks"), () => HttpResponse.json({ attacks: catalogAttacks })),

  http.get(api("/api/datasets"), () => HttpResponse.json(db.datasets)),
  http.post(api("/api/datasets"), async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>;
    const record = { ...body, datasetId: `ds-new-${db.createdDatasets.length + 1}`, status: "processing", error: null };
    db.createdDatasets.push(body);
    db.datasets.push(record);
    return HttpResponse.json(record);
  }),
  http.post(api("/api/datasets/:id/abort"), async ({ params, request }) => {
    const { error } = (await request.json()) as { error?: string };
    const record = db.datasets.find((d) => d.datasetId === params.id);
    if (!record) return HttpResponse.json({ detail: "Dataset not found" }, { status: 404 });
    Object.assign(record, { status: "failed", error });
    return HttpResponse.json(record);
  }),
  http.get(api("/api/datasets/:id/mapping"), () =>
    new HttpResponse("filename,split\nimg1.jpg,train\n", { headers: { "Content-Type": "text/csv" } }),
  ),
  http.post(api("/api/upload"), async ({ request }) => {
    const chunk = await readChunk(request, "uploadId");
    db.datasetChunks.push(chunk);
    if (chunk.chunkIndex < chunk.totalChunks - 1) {
      return HttpResponse.json({ status: "chunk_received", chunkIndex: chunk.chunkIndex });
    }
    return HttpResponse.json({ status: "completed", message: `Plik ${chunk.fileName} został scalony.` });
  }),

  http.get(api("/api/custom-models"), () => HttpResponse.json(db.customModels)),
  http.post(api("/api/custom-models/init-upload"), () => HttpResponse.json({ modelId: "model-new" })),
  http.post(api("/api/models/upload"), async ({ request }) => {
    const chunk = await readChunk(request, "modelId");
    db.modelChunks.push(chunk);
    if (chunk.chunkIndex < chunk.totalChunks - 1) {
      return HttpResponse.json({ status: "chunk_received", chunkIndex: chunk.chunkIndex });
    }
    db.customModels.push({
      modelId: chunk.id,
      name: chunk.name,
      fileName: chunk.fileName,
      uploadedAt: "2026-10-12T12:00:00+00:00",
    });
    return HttpResponse.json({ status: "completed", message: `Model ${chunk.name} został zapisany.` });
  }),
  http.delete(api("/api/custom-models/:id"), ({ params }) => {
    db.customModels = db.customModels.filter((m) => m.modelId !== params.id);
    return HttpResponse.json({ status: "deleted", modelId: params.id });
  }),

  http.get(api("/api/tasks"), () => HttpResponse.json(db.tasks)),
  http.post(api("/api/tasks"), async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>;
    db.createdTasks.push(body);
    const task = { ...body, id: `task-new-${db.createdTasks.length}`, status: "queued", progress: 0 };
    db.tasks.push(task);
    return HttpResponse.json(task);
  }),
  http.delete(api("/api/tasks/:id"), ({ params }) => {
    if (!db.tasks.some((t) => t.id === params.id)) {
      return HttpResponse.json({ detail: "Task not found" }, { status: 404 });
    }
    db.tasks = db.tasks.filter((t) => t.id !== params.id);
    return HttpResponse.json({ status: "deleted", id: params.id });
  }),
  http.post(api("/api/tasks/:id/report/generate"), ({ params }) => {
    db.generatedReports.push(String(params.id));
    return HttpResponse.json({ model: "resnet18" });
  }),
  http.get(api("/api/tasks/:id/report"), ({ params }) => {
    if (!db.generatedReports.includes(String(params.id))) {
      return HttpResponse.json({ detail: "Raport nie istnieje" }, { status: 404 });
    }
    return new HttpResponse("%PDF-1.4 fake", { headers: { "Content-Type": "application/pdf" } });
  }),
];
