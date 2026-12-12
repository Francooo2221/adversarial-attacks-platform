import { expect, Page } from "@playwright/test";

export interface WizardInput {
  analysisName: string;
  dataset: string;
  model: string | RegExp;
  attack?: string | RegExp;
  train?: { mode?: "finetune" | "full"; epochs: number; learningRate?: number };
}

export async function runAnalysisWizard(page: Page, input: WizardInput) {
  await page.goto("/");
  await page.getByPlaceholder("Szukaj datasetu po nazwie...").fill(input.dataset);
  await page.getByText(input.dataset, { exact: true }).click();
  await page.getByRole("button", { name: "Dalej" }).click();

  await expect(page.getByText("Wybierz model analizy")).toBeVisible();
  await page.getByRole("combobox").click();
  await page.getByRole("option", { name: input.model }).click();
  if (input.train) {
    await page.getByRole("radio", { name: input.train.mode === "full" ? /Pełne uczenie/ : /Fine-tuning/ }).click();
    await page.getByLabel("Liczba epok").fill(String(input.train.epochs));
    if (input.train.learningRate !== undefined) {
      await page.getByLabel("Learning rate").fill(String(input.train.learningRate));
    }
  }
  await page.getByRole("button", { name: "Dalej" }).click();

  await page.getByLabel("Nazwa analizy (opcjonalnie)").fill(input.analysisName);
  if (input.attack) {
    await page.getByRole("combobox").click();
    await page.getByRole("option", { name: input.attack }).click();
  }
  await page.getByRole("button", { name: /Rozpocznij/ }).click();

  await expect(page).toHaveURL(/\/tasks$/);
}
