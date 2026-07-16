import { expect, test } from "@playwright/test";

import { BrainDailyPage } from "./pages/BrainDailyPage";

// These tests require the backend API running at http://127.0.0.1:8000.
// Start it with the repository's local persistent dev runner: ./start_app.sh dev.
// They validate FR-6 (session interruption and resume) end-to-end, including
// the SM-4 resume-rate path: an interrupted session is recoverable same-day.

async function registerFresh(page: import("@playwright/test").Page): Promise<string> {
  const app = new BrainDailyPage(page);
  await app.goto();
  await app.openTab("settings");
  await page.getByRole("button", { name: "注册", exact: true }).click();
  const email = `resume-${Date.now()}@example.com`;
  await page.getByTestId("auth-email").fill(email);
  await page.getByTestId("auth-password").fill("StrongPass1");
  await page.getByRole("button", { name: "注册并登录" }).click();
  await expect(page.getByTestId("auth-user-email")).toHaveText(email);
  return email;
}

test.describe("session interruption and resume (FR-6)", () => {
  test("task-level resume: a paused session continues from the next task", async ({ page }) => {
    await registerFresh(page);
    const app = new BrainDailyPage(page);

    // Start training and complete exactly one task, then pause mid-plan.
    await app.openTab("session");
    await app.completeCurrentTask();
    const progressAfterOne = (await app.sessionProgress.textContent()) ?? "";
    expect(progressAfterOne).not.toBe("0%"); // one task done -> progress advanced
    await app.pauseSession();

    // The Today screen now offers "继续训练" (not "开始训练").
    await expect(app.startTrainingButton).toContainText("继续训练");

    // Resume: the completed task is skipped, progress is preserved (not reset).
    await app.startTraining();
    await expect(app.trainingPanel).toBeVisible(); // next task mounted, not the complete panel
    expect(await app.sessionProgress.textContent()).toContain(progressAfterOne);
  });

  test("trial-level resume: a paused Stroop task continues from the next trial", async ({ page }) => {
    await registerFresh(page);
    const app = new BrainDailyPage(page);

    await app.openTab("session");
    await app.advanceToStroop();
    await expect(page.getByTestId("stroop-task")).toBeVisible();

    // Answer two Stroop trials, then pause mid-task (interruptSession flushes
    // the two trials so resume continues from trial 3).
    await page.getByTestId(/^stroop-response-/).first().click();
    await page.getByTestId(/^stroop-response-/).first().click();
    await app.pauseSession();

    await expect(app.startTrainingButton).toContainText("继续训练");
    await app.startTraining();

    // Stroop remounts in resume mode, continuing from trial 3 (not trial 1).
    await expect(page.getByTestId("stroop-task")).toBeVisible();
    await expect(app.stroopProgress).toContainText("3 /");
  });
});
