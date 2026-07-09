import { expect, test } from "@playwright/test";

import { BrainDailyPage } from "./pages/BrainDailyPage";

test.describe("BrainDaily daily training", () => {
  test("user can complete the full daily training flow with real task interaction", async ({
    page,
  }) => {
    const app = new BrainDailyPage(page);

    await app.goto();
    await expect(app.taskCards).toHaveCount(5);
    await expect(page.getByTestId("today-summary")).toContainText("13");
    await expect(page.getByText("仅用于个人趋势跟踪")).toBeVisible();

    await app.startTraining();
    await app.completeAllTasks();

    await app.openTab("progress");
    await expect(page.getByRole("heading", { name: "趋势" })).toBeVisible();
    await expect(page.getByText("完成会话")).toBeVisible();
    await expect(page.getByText("不显示疾病风险、智商或临床结论")).toBeVisible();
  });

  test("user can switch to a shorter light training plan", async ({ page }) => {
    const app = new BrainDailyPage(page);

    await app.goto();
    await expect(page.getByTestId("today-summary")).toContainText("13");

    await app.openTab("settings");
    await page.getByTestId("light-mode-toggle").check();

    await app.openTab("today");
    await expect(page.getByTestId("today-summary")).toContainText("10");
    await expect(app.taskCards).toHaveCount(5);
  });

  test("persists completed task across reload (FR-6 same-day resume)", async ({ page }) => {
    const app = new BrainDailyPage(page);

    await app.goto();
    await app.startTraining();
    await app.completeCurrentTask(); // complete the first (placeholder) task

    // Reload: same-day resume must keep the completed task (FR-6).
    await page.reload();
    await app.openTab("session");
    await expect(app.trainingPanel).toBeVisible();
    // 1 of 5 tasks completed -> 20%.
    await expect(page.getByTestId("session-progress")).toContainText("20%");
    // The session resumed at the second task (Stroop), not the first.
    await expect(page.getByTestId("stroop-task")).toBeVisible();
  });
});
