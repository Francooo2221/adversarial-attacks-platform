import { readFileSync } from "node:fs";
import { Download, expect, Locator, Page } from "@playwright/test";

export function card(page: Page, title: string): Locator {
  return page.locator("[data-slot='card']").filter({ has: page.getByText(title, { exact: true }) });
}

export async function selectOption(page: Page, combobox: Locator, option: string | RegExp) {
  await combobox.click();
  await page.getByRole("option", { name: option }).click();
}

export async function downloadedText(download: Download) {
  return readFileSync((await download.path())!, "utf-8");
}

export async function downloadedBytes(download: Download) {
  return readFileSync((await download.path())!);
}

export async function expectToast(page: Page, text: string | RegExp) {
  await expect(page.locator("[data-sonner-toast]").filter({ hasText: text }).first()).toBeVisible();
}
