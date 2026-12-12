import { expect, test } from "@playwright/test";
import { createDataset, uniqueName } from "../../helpers/api";
import { DATASETS } from "../../fixtures/datasets";

test.describe("Nawigacja i katalog @smoke", () => {
  test("wszystkie strony aplikacji się ładują", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("Wybierz dataset", { exact: true })).toBeVisible();

    for (const [link, heading] of [
      ["Datasety", "Zarządzaj swoimi zbiorami danych"],
      ["Zadania", "Monitoruj postęp aktualnie wykonywanych analiz"],
      ["Modele", "Zarządzaj swoimi wytrenowanymi modelami (.pt)"],
      ["Nowa Analiza", "Wybierz dataset do analizy"],
    ] as const) {
      await page.getByRole("link", { name: link }).click();
      await expect(page.getByText(heading)).toBeVisible();
    }
  });

  test("kreator pokazuje modele i ataki z katalogu backendu", async ({ page, request }) => {
    const datasetName = uniqueName("Katalog");
    await createDataset(request, {
      name: datasetName,
      folder: DATASETS.auto,
      splitMethod: "auto",
      splitConfig: { trainRatio: 70, valRatio: 15, testRatio: 15 },
    });

    await page.goto("/");
    await page.getByText(datasetName, { exact: true }).click();
    await page.getByRole("button", { name: "Dalej" }).click();
    await page.getByRole("combobox").click();

    await expect(page.getByRole("option", { name: /ResNet-18/ })).toBeVisible();
    await expect(page.getByRole("option", { name: /Inception-V3/ })).toBeVisible();
    await page.getByRole("option", { name: /ResNet-18/ }).click();
    await page.getByRole("button", { name: "Dalej" }).click();
    await page.getByRole("combobox").click();

    await expect(page.getByRole("option", { name: /Fast Gradient Sign Method/ })).toBeVisible();
    await expect(page.getByRole("option", { name: /Square Attack/ })).toBeVisible();
  });
});
