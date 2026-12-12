import { expect, test } from "@playwright/test";
import { API_URL, createDataset, findTaskByName, uniqueName, uploadModel, waitForTaskToFinish } from "../../helpers/api";
import { card } from "../../helpers/ui";
import { runAnalysisWizard } from "../../helpers/wizard";
import { DATASETS } from "../../fixtures/datasets";

test.describe("Pełny przebieg: trening i ocena @slow", () => {
  test.setTimeout(10 * 60_000);

  test("fine-tuning, rejestracja wytrenowanego modelu i ocena odporności", async ({ page, request }) => {
    const datasetName = uniqueName("Trening");
    const modelName = uniqueName("Model bazowy");
    const analysisName = uniqueName("Trening + FGSM");
    await createDataset(request, {
      name: datasetName,
      folder: DATASETS.auto,
      splitMethod: "auto",
      splitConfig: { trainRatio: 60, valRatio: 20, testRatio: 20 },
    });
    await uploadModel(request, modelName);

    await runAnalysisWizard(page, {
      analysisName,
      dataset: datasetName,
      model: new RegExp(modelName),
      attack: /Fast Gradient Sign Method/,
      train: { epochs: 1, learningRate: 0.001 },
    });

    const queued = await findTaskByName(request, analysisName);
    expect(queued).toMatchObject({ trainModel: true, trainingMode: "finetune", epochs: 1, learningRate: 0.001 });
    const finished = await waitForTaskToFinish(request, queued.id);
    expect(finished.trainedModelName).toBe(`${analysisName} (wytrenowany)`);
    expect(finished.finalLoss).toEqual(expect.any(Number));

    await page.reload();
    await card(page, analysisName).getByRole("button", { name: "Zobacz szczegóły" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByText("Parametry treningu")).toBeVisible();
    await expect(dialog.getByText("Finalny loss")).toBeVisible();
    await page.keyboard.press("Escape");

    await page.getByRole("link", { name: "Modele" }).click();
    await expect(card(page, `${analysisName} (wytrenowany)`)).toBeVisible();
    const models: Array<{ modelId: string }> = await (await request.get(`${API_URL}/api/custom-models`)).json();
    expect(models.map((m) => m.modelId)).toContain(`trained_${queued.id}`);
  });

  for (const [title, model] of [
    ["wgranego modelu", "custom"],
    ["modelu wbudowanego", "builtin"],
  ] as const) {
    test(`pełne uczenie ${title} i ocena odporności`, async ({ page, request }) => {
      const datasetName = uniqueName("Pełne uczenie");
      const analysisName = uniqueName("Pełne uczenie + FGSM");
      await createDataset(request, {
        name: datasetName,
        folder: DATASETS.auto,
        splitMethod: "auto",
        splitConfig: { trainRatio: 60, valRatio: 20, testRatio: 20 },
      });
      const modelName = uniqueName("Model do resetu");
      if (model === "custom") await uploadModel(request, modelName);

      await runAnalysisWizard(page, {
        analysisName,
        dataset: datasetName,
        model: model === "custom" ? new RegExp(modelName) : /MobileNet-V2/,
        attack: /Fast Gradient Sign Method/,
        train: { mode: "full", epochs: 1, learningRate: 0.001 },
      });

      const queued = await findTaskByName(request, analysisName);
      expect(queued).toMatchObject({ trainModel: true, trainingMode: "full", epochs: 1, learningRate: 0.001 });
      const finished = await waitForTaskToFinish(request, queued.id);
      expect(finished.status).toBe("completed");
      expect(finished.finalLoss).toEqual(expect.any(Number));

      await page.reload();
      await card(page, analysisName).getByRole("button", { name: "Zobacz szczegóły" }).click();
      await expect(page.getByRole("dialog").getByText("Pełne uczenie", { exact: true })).toBeVisible();
    });
  }
});
