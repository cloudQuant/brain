import { expect, test } from "@playwright/test";

import { BrainDailyPage } from "./pages/BrainDailyPage";

const FIXED_NOW = new Date("2026-07-16T08:00:00+08:00");
const CORE_TASKS = [
  "visual-n-back",
  "stroop",
  "schulte-table",
  "visual-search",
  "delayed-recall",
] as const;

test.describe("BrainDaily daily training", () => {
  test("user can complete the full daily training flow with real task interaction", async ({
    page,
  }) => {
    test.setTimeout(120_000);
    const app = new BrainDailyPage(page);
    await app.installClock(FIXED_NOW);

    await app.goto();
    await expect(app.taskCards).toHaveCount(14);
    await app.selectTasks(CORE_TASKS);
    const selectedCount = CORE_TASKS.length;
    await expect(page.getByTestId("today-summary")).toContainText(`${selectedCount}训练任务`);
    await expect(page.getByText("仅用于个人趋势跟踪")).toBeVisible();

    await app.startTraining();
    await app.completeAllTasks();

    await app.openTab("progress");
    await expect(page.getByRole("heading", { name: "趋势" })).toBeVisible();
    await expect(page.getByText("完成会话")).toBeVisible();
    await expect(page.getByTestId("task-score-history")).toContainText("Visual N-Back");
    await expect(page.locator(".score-history-row")).toHaveCount(selectedCount);
    await expect(page.getByText("不显示疾病风险、智商或临床结论")).toBeVisible();
  });

  test("user can switch to a shorter light training plan", async ({ page }) => {
    const app = new BrainDailyPage(page);
    await app.installClock(FIXED_NOW);

    await app.goto();
    await expect(app.taskCards).toHaveCount(14);

    await app.openTab("settings");
    await page.getByTestId("light-mode-toggle").check();

    await app.openTab("today");
    await expect(page.getByTestId("today-summary")).toContainText("6分钟计划");
    await expect(page.getByTestId("today-summary")).toContainText("3训练任务");
    await expect(page.locator('[data-testid="task-selector"]:checked')).toHaveCount(3);
    await expect(app.taskCards).toHaveCount(14);
  });

  test("persists completed task across reload (FR-6 same-day resume)", async ({ page }) => {
    const app = new BrainDailyPage(page);
    await app.installClock(FIXED_NOW);

    await app.goto();
    await app.selectTasks(["visual-n-back", "stroop"]);
    const selectedCount = 2;
    await app.startTraining();
    await app.completeCurrentTask();

    // Reload: same-day resume must keep the completed task (FR-6).
    await page.reload();
    await app.openTab("session");
    await expect(app.trainingPanel).toBeVisible();
    await expect(page.getByTestId("session-progress")).toContainText(
      `${Math.round(100 / selectedCount)}%`,
    );
    await expect(page.getByTestId("stroop-task")).toBeVisible();
  });
});
