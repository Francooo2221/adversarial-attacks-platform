import { existsSync } from "node:fs";
import { generateDatasets, MODEL_FILE } from "./fixtures/datasets";
import { API_URL } from "./helpers/api";

const APP_URL = process.env.E2E_BASE_URL ?? "http://localhost:5173";

async function waitFor(url: string, timeoutMs = 120_000) {
  const deadline = Date.now() + timeoutMs;
  let lastError: unknown;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url);
      if (response.ok) return;
      lastError = new Error(`HTTP ${response.status}`);
    } catch (error) {
      lastError = error;
    }
    await new Promise((resolve) => setTimeout(resolve, 1_000));
  }
  throw new Error(`${url} niedostępny (${lastError}). Uruchom stos: npm run stack:up`);
}

export default async function globalSetup() {
  generateDatasets();
  if (!existsSync(MODEL_FILE)) {
    throw new Error(`Brak ${MODEL_FILE}. Wygeneruj model testowy: npm run fixtures:model`);
  }
  await waitFor(`${API_URL}/api/models`);
  await waitFor(APP_URL);
}
