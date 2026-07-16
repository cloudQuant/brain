import { expect, test } from "@playwright/test";

import { BrainDailyPage } from "./pages/BrainDailyPage";

test.describe("Schulte layout", () => {
  test("keeps desktop grid cells compact and square", async ({ page }) => {
    const app = new BrainDailyPage(page);
    await app.goto();

    await page.getByTestId("start-task-schulte-table").click();

    const cell = page.locator(".schulte-cell").first();
    await expect(cell).toBeVisible();
    const box = await cell.boundingBox();

    expect(box).not.toBeNull();
    expect(box!.width).toBeLessThanOrEqual(56);
    expect(box!.height).toBeLessThanOrEqual(56);
    expect(Math.abs(box!.width - box!.height)).toBeLessThanOrEqual(1);
  });
});
