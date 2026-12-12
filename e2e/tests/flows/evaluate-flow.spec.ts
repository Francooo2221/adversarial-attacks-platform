import { expect, test } from "@playwright/test";
import { createDataset, findTaskByName, uniqueName, uploadModel, waitForTaskToFinish } from "../../helpers/api";
import { card, downloadedBytes } from "../../helpers/ui";
import { runAnalysisWizard } from "../../helpers/wizard";
import { DATASETS } from "../../fixtures/datasets";

test.describe("Pełny przebieg: ocena odporności modelu @slow", () => {
  test.setTimeout(10 * 60_000);

  test("kreator -> kolejka -> worker -> wyniki na liście -> raport PDF", async ({ page, request }) => {
    const datasetName = uniqueName("Ewaluacja");
    const modelName = uniqueName("Model ewaluacji");
    const analysisName = uniqueName("FGSM na MobileNet");
    await createDataset(request, {
      name: datasetName,
      folder: DATASETS.auto,
      splitMethod: "auto",
      splitConfig: { trainRatio: 60, valRatio: 20, testRatio: 20 },
    });
    await uploadModel(request, modelName);

    await runAnalysisWizard(page, { analysisName, dataset: datasetName, model: new RegExp(modelName), attack: /Fast Gradient Sign Method/ });

    const queued = await findTaskByName(request, analysisName);
    await expect(card(page, analysisName)).toBeVisible();
    const finished = await waitForTaskToFinish(request, queued.id);
    expect(finished.totalImages).toBeGreaterThan(0);
    expect(finished.imagesProcessed).toBe(finished.totalImages);

    await page.reload();
    const taskCard = card(page, analysisName);
    await expect(taskCard.getByText("Zakończone")).toBeVisible();
    await expect(taskCard.getByText("Dokładność przed atakiem")).toBeVisible();
    await expect(taskCard.getByText(`${finished.cleanAccuracy}%`).first()).toBeVisible();
    await expect(taskCard.getByText("Dokładność po ataku")).toBeVisible();
    await expect(taskCard.getByText("Atak: FGSM")).toBeVisible();

    const downloadPromise = page.waitForEvent("download");
    await taskCard.getByRole("button", { name: "Generuj raport" }).click();
    const report = await downloadedBytes(await downloadPromise);
    expect(report.subarray(0, 4).toString()).toBe("%PDF");
  });
});
