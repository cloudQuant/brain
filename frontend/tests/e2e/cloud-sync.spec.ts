import { expect, test } from "@playwright/test";

import { BrainDailyPage } from "./pages/BrainDailyPage";

// These tests require the backend API running at http://127.0.0.1:8000.
// Start it with the repository's local persistent dev runner: ./start_app.sh dev.

test.describe("cloud-synced training (authenticated)", () => {
  test("register, complete a session, and see real backend-backed progress", async ({ page }) => {
    const app = new BrainDailyPage(page);
    await app.goto();

    await app.openTab("settings");
    await page.getByRole("button", { name: "注册", exact: true }).click();
    const email = `e2e-${Date.now()}@example.com`;
    await page.getByTestId("auth-email").fill(email);
    await page.getByTestId("auth-password").fill("StrongPass1");
    await page.getByRole("button", { name: "注册并登录" }).click();
    await expect(page.getByTestId("auth-user-email")).toHaveText(email);

    // The session tab fetches the plan from the API and ships trials to the backend.
    await app.openTab("session");
    await app.completeAllTasks();

    // Progress is now backed by real backend telemetry: at least one domain has
    // enough data to render a trend bar instead of "数据不足".
    await app.openTab("progress");
    await expect(page.getByText("完成会话")).toBeVisible();
    await expect(page.locator(".trend-list progress").first()).toBeVisible();
    await expect(page.getByTestId("task-score-history")).toContainText("Visual N-Back");
    await expect.poll(() => page.locator(".score-history-row").count()).toBeGreaterThan(0);
  });
});
