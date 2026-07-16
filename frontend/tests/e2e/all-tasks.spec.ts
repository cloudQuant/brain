import { expect, test } from "@playwright/test";

import {
  ALL_TASK_SLUGS,
  BrainDailyPage,
} from "./pages/BrainDailyPage";

test.describe("all task library components", () => {
  test.beforeAll(() => {
    expect(ALL_TASK_SLUGS).toHaveLength(14);
  });

  for (const taskSlug of ALL_TASK_SLUGS) {
    test(`${taskSlug} can be selected, entered, and completed through its real component`, async ({ page }) => {
      const app = new BrainDailyPage(page);
      await app.installClock(new Date("2026-07-16T08:00:00+08:00"));
      await app.goto();

      await expect(app.taskCards).toHaveCount(14);
      await app.startTaskFromLibrary(taskSlug);

      await expect(app.taskComponent(taskSlug)).toBeVisible();
      await app.completeCurrentTask();
      await expect(app.sessionComplete).toBeVisible();

      await app.openTab("progress");
      await expect(page.locator(".score-history-row")).toHaveCount(1);
      const savedTaskSlug = await page.evaluate(() => {
        const key = Object.keys(localStorage).find((candidate) => candidate.startsWith("braindaily:state:"));
        const state = key ? JSON.parse(localStorage.getItem(key) ?? "null") : null;
        return state?.taskScoreHistory?.[0]?.taskSlug ?? null;
      });
      expect(savedTaskSlug).toBe(taskSlug);
    });
  }
});
