import { expect, Page, test } from "@playwright/test";
import { uniqueName } from "../../helpers/api";
import { card, downloadedText, selectOption } from "../../helpers/ui";
import { DATASETS } from "../../fixtures/datasets";

async function startNewDataset(page: Page, name: string, folder: string) {
  await page.goto("/datasets");
  await page.getByRole("button", { name: "Dodaj Dataset" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Nazwa datasetu").fill(name);
  await dialog.locator('input[type="file"]').setInputFiles(folder);
  await expect(dialog.getByText(/Wykryte pliki: \d+/)).toBeVisible();
  return dialog;
}

test.describe("Datasety @smoke", () => {
  test("upload folderu z podziałem automatycznym i pobranie mappingu", async ({ page }) => {
    const name = uniqueName("Zwierzęta");

    const dialog = await startNewDataset(page, name, DATASETS.auto);
    await dialog.getByRole("button", { name: "Dalej" }).click();
    await dialog.getByRole("button", { name: "Zakończ" }).click();

    await expect(dialog).toBeHidden();
    const datasetCard = card(page, name);
    await expect(datasetCard.getByText("Metoda podziału: auto")).toBeVisible();
    await expect(datasetCard.getByText("Przetwarzanie...")).toBeHidden();
    await expect(datasetCard.getByText("Błąd przetwarzania")).toBeHidden();

    const downloadPromise = page.waitForEvent("download");
    await datasetCard.getByRole("button", { name: "Pobierz mapping" }).click();
    const download = await downloadPromise;

    expect(download.suggestedFilename()).toMatch(/_mapping\.csv$/);
    const rows = (await downloadedText(download)).trim().split(/\r?\n/);
    expect(rows[0]).toBe("filename,split");
    expect(rows).toHaveLength(1 + 20);
    expect(new Set(rows.slice(1).map((row) => row.split(",")[1]))).toEqual(new Set(["train", "val", "test"]));
  });

  test("upload z ręcznym podziałem na wskazane foldery", async ({ page }) => {
    const name = uniqueName("Podzielone");

    const dialog = await startNewDataset(page, name, DATASETS.manual);
    await dialog.getByRole("button", { name: "Dalej" }).click();
    await dialog.getByText("Ręczny podział").click();
    const [train, val, testFolder] = await dialog.getByRole("combobox").all();
    await selectOption(page, train, "train");
    await selectOption(page, val, "val");
    await selectOption(page, testFolder, "test");
    await dialog.getByRole("button", { name: "Zakończ" }).click();

    await expect(dialog).toBeHidden();
    await expect(card(page, name).getByText("Metoda podziału: manual")).toBeVisible();
    await expect(card(page, name).getByRole("button", { name: "Pobierz mapping" })).toBeEnabled();
  });

  test("błędny podział jest odrzucany przez backend i widoczny na liście", async ({ page }) => {
    const name = uniqueName("Zły podział");

    const dialog = await startNewDataset(page, name, DATASETS.manual);
    await dialog.getByRole("button", { name: "Dalej" }).click();
    await dialog.getByText("Ręczny podział").click();
    const [train, val, testFolder] = await dialog.getByRole("combobox").all();
    await selectOption(page, train, "train");
    await selectOption(page, val, "val");
    await selectOption(page, testFolder, "train");
    await dialog.getByRole("button", { name: "Zakończ" }).click();

    await expect(dialog).toBeHidden();
    const datasetCard = card(page, name);
    await expect(datasetCard.getByText("Błąd przetwarzania")).toBeVisible();
    await expect(datasetCard.getByText("Foldery podziału muszą być różne.")).toBeVisible();
    await expect(datasetCard.getByRole("button", { name: "Pobierz mapping" })).toBeDisabled();
  });
});
