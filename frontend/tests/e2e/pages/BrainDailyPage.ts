import { expect, type Locator, type Page } from "@playwright/test";

export class BrainDailyPage {
  readonly page: Page;
  readonly startTrainingButton: Locator;
  readonly taskCards: Locator;
  readonly trainingPanel: Locator;
  readonly sessionComplete: Locator;

  constructor(page: Page) {
    this.page = page;
    this.startTrainingButton = page.getByTestId("start-training");
    this.taskCards = page.getByTestId("task-card");
    this.trainingPanel = page.getByTestId("training-panel");
    this.sessionComplete = page.getByTestId("session-complete");
  }

  async goto() {
    await this.page.goto("/");
    await expect(this.page.getByText("BrainDaily")).toBeVisible();
    await expect(this.page.getByRole("heading", { name: "今日训练" })).toBeVisible();
  }

  async startTraining() {
    await this.startTrainingButton.click();
    await expect(this.page.getByRole("heading", { name: "训练" })).toBeVisible();
  }

  /** Complete whatever task is currently mounted, exercising real controls. */
  async completeCurrentTask() {
    await expect(this.trainingPanel).toBeVisible();

    const placeholder = this.page.getByTestId("placeholder-complete");
    if (await placeholder.isVisible()) {
      await placeholder.click();
      return;
    }

    const stroopEnd = this.page.getByTestId("stroop-end-early");
    if (await stroopEnd.isVisible()) {
      // Record one real Stroop trial (monotonic-clock reaction time).
      await this.page.getByTestId(/^stroop-response-/).first().click();
      await expect(this.page.getByTestId("task-score")).toBeVisible();
      await stroopEnd.click();
      return;
    }

    const schulteEnd = this.page.getByTestId("schulte-end-early");
    if (await schulteEnd.isVisible()) {
      // Click the first correct Schulte cell to record a real trial.
      await this.page.getByTestId("schulte-cell-1").click();
      await expect(this.page.getByTestId("task-score")).toBeVisible();
      await schulteEnd.click();
      return;
    }

    throw new Error("no completable task control found on the training panel");
  }

  async completeAllTasks() {
    for (let index = 0; index < 5; index += 1) {
      await this.completeCurrentTask();
    }
    await expect(this.sessionComplete).toBeVisible();
  }

  async openTab(tab: "today" | "session" | "progress" | "settings") {
    await this.page.getByTestId(`nav-${tab}`).click();
  }
}
