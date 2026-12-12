import { http, HttpResponse } from "msw";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { API_BASE_URL } from "../../api/config";
import { server } from "../../../test/msw/server";
import { catalogAttacks, catalogModels } from "../../../test/msw/fixtures";

async function freshConstants() {
  vi.resetModules();
  return import("./constants");
}

describe("loadModelsAndAttacks - katalog z backendu", () => {
  beforeEach(() => {
    vi.spyOn(console, "error").mockImplementation(() => {});
  });

  it("powinien wczytać modele i ataki z API", async () => {
    const constants = await freshConstants();

    await constants.loadModelsAndAttacks();

    expect(constants.MODELS).toEqual(catalogModels);
    expect(constants.ATTACK_TYPES).toEqual(catalogAttacks);
  });

  it("powinien zachować puste listy, gdy backend zwróci błąd", async () => {
    server.use(
      http.get(`${API_BASE_URL}/api/models`, () => HttpResponse.json({}, { status: 500 })),
      http.get(`${API_BASE_URL}/api/attacks`, () => HttpResponse.json({}, { status: 500 })),
    );
    const constants = await freshConstants();

    await constants.loadModelsAndAttacks();

    expect(constants.MODELS).toEqual([]);
    expect(constants.ATTACK_TYPES).toEqual([]);
  });

  it("nie powinien rzucać wyjątku, gdy backend jest niedostępny", async () => {
    server.use(http.get(`${API_BASE_URL}/api/models`, () => HttpResponse.error()));
    const constants = await freshConstants();

    await expect(constants.loadModelsAndAttacks()).resolves.toBeUndefined();
    expect(console.error).toHaveBeenCalled();
  });

  it("limity treningu powinny odpowiadać walidacji backendu", async () => {
    const { TRAINING_DEFAULTS } = await freshConstants();

    expect(TRAINING_DEFAULTS).toEqual({
      epochs: 3, epochsMin: 1, epochsMax: 50,
      learningRate: 0.0001, learningRateMin: 0.00001, learningRateMax: 0.1,
      fullEpochs: 20, fullLearningRate: 0.001,
    });
  });
});
