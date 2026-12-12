import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { APIRequestContext, expect } from "@playwright/test";
import JSZip from "jszip";
import { MODEL_FILE } from "../fixtures/datasets";

export const API_URL = process.env.E2E_API_URL ?? "http://localhost:3000";

export interface Task {
  id: string;
  name: string;
  status: "queued" | "running" | "completed" | "failed";
  error?: string;
  [key: string]: unknown;
}

export function uniqueName(prefix: string) {
  return `${prefix} ${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
}

async function zipFolder(dir: string) {
  const zip = new JSZip();
  const root = path.basename(dir);
  const walk = (current: string) => {
    for (const entry of readdirSync(current)) {
      const full = path.join(current, entry);
      if (statSync(full).isDirectory()) walk(full);
      else zip.file(path.posix.join(root, path.relative(dir, full).split(path.sep).join("/")), readFileSync(full));
    }
  };
  walk(dir);
  return zip.generateAsync({ type: "nodebuffer" });
}

export async function createDataset(
  request: APIRequestContext,
  options: { name: string; folder: string; splitMethod: "auto" | "manual"; splitConfig: Record<string, unknown>; isAttacked?: boolean },
) {
  const created = await request.post(`${API_URL}/api/datasets`, {
    data: { name: options.name, splitMethod: options.splitMethod, splitConfig: options.splitConfig, isAttacked: options.isAttacked ?? false },
  });
  expect(created.ok()).toBeTruthy();
  const { datasetId } = await created.json();

  const upload = await request.post(`${API_URL}/api/upload`, {
    multipart: {
      chunkIndex: "0",
      totalChunks: "1",
      uploadId: datasetId,
      fileName: `${path.basename(options.folder)}.zip`,
      chunk: { name: "blob", mimeType: "application/octet-stream", buffer: await zipFolder(options.folder) },
    },
  });
  expect(await upload.json()).toMatchObject({ status: "completed" });
  return datasetId as string;
}

export async function uploadModel(request: APIRequestContext, name: string) {
  const { modelId } = await (await request.post(`${API_URL}/api/custom-models/init-upload`)).json();
  const response = await request.post(`${API_URL}/api/models/upload`, {
    multipart: {
      chunkIndex: "0",
      totalChunks: "1",
      modelId,
      fileName: "tiny_model.pt",
      name,
      chunk: { name: "blob", mimeType: "application/octet-stream", buffer: readFileSync(MODEL_FILE) },
    },
  });
  expect(await response.json()).toMatchObject({ status: "completed" });
  return modelId as string;
}

export async function deleteAllTasks(request: APIRequestContext) {
  const tasks: Task[] = await (await request.get(`${API_URL}/api/tasks`)).json();
  for (const task of tasks) await request.delete(`${API_URL}/api/tasks/${task.id}`);
}

export async function findTaskByName(request: APIRequestContext, name: string): Promise<Task> {
  let task: Task | undefined;
  await expect.poll(async () => {
    const tasks: Task[] = await (await request.get(`${API_URL}/api/tasks`)).json();
    task = tasks.find((t) => t.name === name);
    return task !== undefined;
  }, { message: `zadanie "${name}" nie pojawiło się w API` }).toBe(true);
  return task!;
}

export async function waitForTaskToFinish(request: APIRequestContext, taskId: string, timeoutMs = 8 * 60_000): Promise<Task> {
  let task: Task | undefined;
  await expect.poll(async () => {
    task = await (await request.get(`${API_URL}/api/tasks/${taskId}`)).json();
    return task!.status;
  }, { timeout: timeoutMs, intervals: [1_000, 2_000, 5_000], message: `zadanie ${taskId} nie zakończyło się` })
    .toMatch(/^(completed|failed)$/);
  expect(task!.status, `worker zgłosił błąd: ${task!.error}`).toBe("completed");
  return task!;
}
