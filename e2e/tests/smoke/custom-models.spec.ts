import { expect, test } from "@playwright/test";
import { uniqueName } from "../../helpers/api";
import { card, expectToast } from "../../helpers/ui";
import { MODEL_FILE } from "../../fixtures/datasets";

test.describe("Modele użytkownika @smoke", () => {
  test("upload pliku .pt, widoczność na liście i usunięcie", async ({ page }) => {
    const name = uniqueName("Mój MobileNet");

    await page.goto("/custom-models");
    await page.getByRole("button", { name: "Dodaj Model" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Nazwa modelu").fill(name);
    await dialog.getByLabel("Plik modelu (.pt)").setInputFiles(MODEL_FILE);
    await dialog.getByRole("button", { name: "Dodaj model" }).click();

    await expect(dialog).toBeHidden();
    const modelCard = card(page, name);
    await expect(modelCard.getByText("tiny_model.pt")).toBeVisible();

    await modelCard.getByRole("button", { name: "Usuń" }).click();
    await page.getByRole("alertdialog").getByRole("button", { name: "Usuń" }).click();
    await expectToast(page, "Model usunięty.");
    await expect(modelCard).toHaveCount(0);
  });

  test("plik o niedozwolonym rozszerzeniu jest odrzucany", async ({ page }) => {
    await page.goto("/custom-models");
    await page.getByRole("button", { name: "Dodaj Model" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Nazwa modelu").fill(uniqueName("Zły plik"));
    await dialog.getByLabel("Plik modelu (.pt)").setInputFiles({
      name: "model.onnx",
      mimeType: "application/octet-stream",
      buffer: Buffer.from("not a torch model"),
    });
    await dialog.getByRole("button", { name: "Dodaj model" }).click();

    await expectToast(page, "Dozwolone są tylko pliki .pt lub .pth");
    await expect(dialog).toBeVisible();
  });
});
