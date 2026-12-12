import { expect, test } from "@playwright/test";
import { createDataset, findTaskByName, uniqueName, uploadModel, waitForTaskToFinish } from "../../helpers/api";
import { card } from "../../helpers/ui";
import { runAnalysisWizard } from "../../helpers/wizard";
import { DATASETS } from "../../fixtures/datasets";

test.describe("Pełny przebieg: dataset zaatakowany lokalnie @slow", () => {
  test.setTimeout(10 * 60_000);

  test("ocena bez uruchamiania ataku - porównanie test vs attacked_test", async ({ page, request }) => {
    const datasetName = uniqueName("Zaatakowany");
    const modelName = uniqueName("Model do zaatakowanych");
    const analysisName = uniqueName("Ocena zaatakowanego");
    await createDataset(request, {
      name: datasetName,
      folder: DATASETS.attacked,
      splitMethod: "manual",
      isAttacked: true,
      splitConfig: {
        manualTrainFolder: "train",
        manualValFolder: "val",
        manualTestFolder: "test",
        manualAttackedTestFolder: "attacked_test",
      },
    });
    await uploadModel(request, modelName);

    await page.goto("/");
    await page.getByText(datasetName, { exact: true }).click();
    await page.getByRole("button", { name: "Dalej" }).click();
    await page.getByRole("combobox").click();
    await page.getByRole("option", { name: new RegExp(modelName) }).click();
    await page.getByRole("button", { name: "Dalej" }).click();
    await expect(page.getByText("Podsumowanie analizy")).toBeVisible();
    await expect(page.getByRole("combobox")).toHaveCount(0);

    await runAnalysisWizard(page, { analysisName, dataset: datasetName, model: new RegExp(modelName) });

    const queued = await findTaskByName(request, analysisName);
    expect(queued.attack).toBeNull();
    const finished = await waitForTaskToFinish(request, queued.id);
    expect(finished.totalImages).toBe(6);

    await page.reload();
    const taskCard = card(page, analysisName);
    await expect(taskCard.getByText("Zakończone")).toBeVisible();
    await expect(taskCard.getByText("Atak: Brak (dataset już zaatakowany)")).toBeVisible();
    await expect(taskCard.getByText("Dokładność po ataku")).toBeVisible();
  });
});
