import { expect, test } from "@playwright/test";

import { BrainDailyPage } from "./pages/BrainDailyPage";

test.describe("task selection", () => {
  test("user can start the selected training type from its task card", async ({ page }) => {
    const app = new BrainDailyPage(page);
    await app.goto();

    await page.getByTestId("start-task-stroop").click();

    await expect(app.trainingPanel).toBeVisible();
    await expect(page.getByTestId("stroop-task")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Stroop" })).toBeVisible();
  });

  test("discards a completed plan from the pre-launch placeholder task version", async ({ page }) => {
    await page.addInitScript(() => {
      const now = new Date();
      const planDate = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(
        now.getDate(),
      ).padStart(2, "0")}`;
      localStorage.setItem(
        "braindaily:state:v1",
        JSON.stringify({
          version: 1,
          planDate,
          lightMode: false,
          reducedMotion: false,
          soundEnabled: true,
          completedTaskSlugs: [
            "visual-n-back",
            "stroop",
            "schulte-table",
            "visual-search",
            "delayed-recall",
          ],
          completedSessions: 1,
          planStatus: "completed",
        }),
      );
    });

    const app = new BrainDailyPage(page);
    await app.goto();
    await page.getByTestId("start-task-visual-search").click();

    await expect(app.trainingPanel).toBeVisible();
    await expect(page.getByTestId("visual-search-task")).toBeVisible();
  });
});
