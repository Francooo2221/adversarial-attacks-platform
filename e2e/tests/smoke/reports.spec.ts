import { expect, test } from "@playwright/test";
import { API_URL, deleteAllTasks, Task } from "../../helpers/api";
import { card, downloadedBytes } from "../../helpers/ui";

test.describe("Historia zadań i raporty @smoke", () => {
  test.beforeEach(async ({ request }) => {
    await deleteAllTasks(request);
  });

  test("raport PDF zakończonego zadania i usunięcie zadania", async ({ page, request }) => {
    const seeded: Task = await (await request.post(`${API_URL}/api/dev/seed-fake-task`)).json();
    expect(seeded.status).toBe("completed");

    await page.goto("/tasks");
    const taskCard = card(page, seeded.name);
    await expect(taskCard.getByText("Zakończone")).toBeVisible();

    const downloadPromise = page.waitForEvent("download");
    await taskCard.getByRole("button", { name: "Generuj raport" }).click();
    const download = await downloadPromise;

    expect(download.suggestedFilename()).toBe(`raport_${seeded.id}.pdf`);
    expect((await downloadedBytes(download)).subarray(0, 4).toString()).toBe("%PDF");

    await taskCard.getByRole("button", { name: "Usuń" }).click();
    await expect(taskCard).toHaveCount(0);
    expect((await request.get(`${API_URL}/api/tasks/${seeded.id}`)).status()).toBe(404);
  });

  test("szczegóły zadania pokazują model, atak i wyniki", async ({ page, request }) => {
    const seeded: Task = await (await request.post(`${API_URL}/api/dev/seed-fake-task`)).json();

    await page.goto("/tasks");
    await card(page, seeded.name).getByRole("button", { name: "Zobacz szczegóły" }).click();

    const dialog = page.getByRole("dialog");
    await expect(dialog.getByRole("heading", { name: seeded.name })).toBeVisible();
    await expect(dialog.getByText(String(seeded.model), { exact: true })).toBeVisible();
    await expect(dialog.getByText("Wyniki")).toBeVisible();
  });
});
