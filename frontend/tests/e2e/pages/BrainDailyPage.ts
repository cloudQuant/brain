import { expect, type Locator, type Page } from "@playwright/test";

export const TASK_COMPONENT_TEST_IDS = {
  "visual-n-back": "nback-task",
  stroop: "stroop-task",
  "schulte-table": "schulte-task",
  "visual-search": "visual-search-task",
  "delayed-recall": "delayed-recall-task",
  "digit-span": "digit-span-task",
  "dual-task": "dual-task",
  "word-fluency": "word-fluency",
  "face-recognition": "face-recognition",
  "precision-reaction": "precision-reaction-task",
  "auditory-memory": "auditory-memory",
  "decision-making": "decision-making",
  "mindful-breathing": "mindful-breathing",
  "body-scan": "body-scan",
} as const;

export type BrainDailyTaskSlug = keyof typeof TASK_COMPONENT_TEST_IDS;
export const ALL_TASK_SLUGS = Object.keys(TASK_COMPONENT_TEST_IDS) as BrainDailyTaskSlug[];

export class BrainDailyPage {
  readonly page: Page;
  readonly startTrainingButton: Locator;
  readonly taskCards: Locator;
  readonly trainingPanel: Locator;
  readonly sessionComplete: Locator;
  private clockInstalled = false;

  constructor(page: Page) {
    this.page = page;
    this.startTrainingButton = page.getByTestId("start-training");
    this.taskCards = page.getByTestId("task-card");
    this.trainingPanel = page.getByTestId("training-panel");
    this.sessionComplete = page.getByTestId("session-complete");
  }

  get startTrainingLabel(): Promise<string> {
    return this.startTrainingButton.textContent() ?? Promise.resolve("");
  }

  get sessionProgress(): Locator {
    return this.page.getByTestId("session-progress");
  }

  get stroopProgress(): Locator {
    return this.page.getByTestId("stroop-progress");
  }

  async installClock(time = new Date()) {
    if (this.clockInstalled) {
      return;
    }
    await this.page.clock.install({ time });
    this.clockInstalled = true;
  }

  taskComponent(slug: BrainDailyTaskSlug): Locator {
    return this.page.getByTestId(TASK_COMPONENT_TEST_IDS[slug]);
  }

  taskCard(slug: BrainDailyTaskSlug): Locator {
    return this.page.locator("article.task-card").filter({
      has: this.page.getByTestId(`start-task-${slug}`),
    });
  }

  taskSelector(slug: BrainDailyTaskSlug): Locator {
    return this.taskCard(slug).getByTestId("task-selector");
  }

  async goto() {
    await this.installClock();
    await this.page.goto("/");
    await expect(this.page.getByText("BrainDaily")).toBeVisible();
    await expect(this.page.getByRole("heading", { name: "今日训练" })).toBeVisible();
  }

  async startTraining() {
    await this.startTrainingButton.click();
    await expect(this.page.getByRole("heading", { name: "训练", exact: true })).toBeVisible();
  }

  async selectTasks(slugs: readonly BrainDailyTaskSlug[]) {
    if (slugs.length === 0) {
      throw new Error("at least one task must be selected");
    }
    const selected = new Set(slugs);
    for (const slug of ALL_TASK_SLUGS) {
      const selector = this.taskSelector(slug);
      const shouldBeChecked = selected.has(slug);
      if ((await selector.isChecked()) !== shouldBeChecked) {
        await selector.setChecked(shouldBeChecked, { force: true });
      }
    }
    await expect(this.page.locator('[data-testid="task-selector"]:checked')).toHaveCount(selected.size);
  }

  async startSelectedTasks(slugs: readonly BrainDailyTaskSlug[]) {
    await this.selectTasks(slugs);
    await this.startTraining();
  }

  async startTaskFromLibrary(slug: BrainDailyTaskSlug) {
    await this.startSelectedTasks([slug]);
    await expect(this.taskComponent(slug)).toBeVisible();
  }

  private async visibleTaskSlugs(): Promise<BrainDailyTaskSlug[]> {
    const visible: BrainDailyTaskSlug[] = [];
    for (const slug of ALL_TASK_SLUGS) {
      if (await this.taskComponent(slug).isVisible()) {
        visible.push(slug);
      }
    }
    return visible;
  }

  async currentTaskSlug(): Promise<BrainDailyTaskSlug> {
    await expect.poll(async () => (await this.visibleTaskSlugs()).length).toBe(1);
    const [slug] = await this.visibleTaskSlugs();
    if (!slug) {
      throw new Error("no real task component is mounted");
    }
    return slug;
  }

  private async progressRange(testId: string): Promise<{ current: number; total: number }> {
    const text = (await this.page.getByTestId(testId).textContent()) ?? "";
    const values = [...text.matchAll(/\d+/g)].map((match) => Number(match[0]));
    if (values.length < 2 || values[0] === undefined || values[1] === undefined || values[1] <= 0) {
      throw new Error(`could not read task progress from ${testId}: ${text}`);
    }
    return { current: values[0], total: values[1] };
  }

  private async completeNBack() {
    const { current, total } = await this.progressRange("nback-progress");
    for (let trial = current; trial <= total; trial += 1) {
      await this.page.getByTestId("nback-response-no").click();
    }
  }

  private async completeStroop() {
    const { current, total } = await this.progressRange("stroop-progress");
    for (let trial = current; trial <= total; trial += 1) {
      await this.page.getByTestId(/^stroop-response-/).first().click();
    }
  }

  private async completeSchulte() {
    const { current, total } = await this.progressRange("schulte-progress");
    for (let value = current + 1; value <= total; value += 1) {
      await this.page.getByTestId(`schulte-cell-${value}`).click();
    }
  }

  private async completeVisualSearch() {
    const { current, total } = await this.progressRange("visual-search-progress");
    for (let trial = current; trial <= total; trial += 1) {
      await this.page.getByTestId("visual-search-start").click();
      await this.page.getByTestId("visual-search-target").click();
    }
  }

  private async completeDelayedRecall() {
    await this.page.getByTestId("delayed-recall-start-delay").click();
    await this.page.clock.runFor("09:00");
    await expect(this.page.getByTestId("delayed-recall-options")).toBeVisible();
    for (const option of await this.page.getByTestId("delayed-recall-target-option").all()) {
      await option.click();
    }
    await this.page.getByTestId("delayed-recall-submit").click();
  }

  private async completeDigitSpan() {
    const { total } = await this.progressRange("digit-span-progress");
    for (let round = 0; round < total; round += 1) {
      await this.page.clock.runFor(10_000);
      await expect(this.page.locator('input[data-testid="digit-input"]')).toBeVisible();
      await this.page.locator('input[data-testid="digit-input"]').fill("0");
      await this.page.getByTestId("digit-submit").click();
      await this.page.clock.runFor(1_200);
    }
  }

  private async completeDualTask() {
    const { current, total } = await this.progressRange("dual-progress");
    for (let round = current; round <= total; round += 1) {
      await this.page.getByTestId("dual-step").click();
      await this.page.clock.runFor(1_000);
    }
  }

  private async completeWordFluency() {
    const { current, total } = await this.progressRange("fluency-progress");
    for (let round = current; round <= total; round += 1) {
      await this.taskComponent("word-fluency").getByRole("button", { name: "提前提交" }).click();
      await this.page.clock.runFor(1_500);
    }
  }

  private async completeFaceRecognition() {
    const { current, total } = await this.progressRange("face-progress");
    await this.page.clock.runFor(10_000);
    for (let round = current; round <= total; round += 1) {
      await expect(this.page.getByTestId("face-recognition-test")).toBeVisible();
      await this.page.getByTestId("face-same").click();
      await this.page.clock.runFor(1_200);
    }
  }

  private async completePrecisionReaction() {
    const { current, total } = await this.progressRange("precision-progress");
    for (let round = current; round <= total; round += 1) {
      await this.page.clock.runFor(5_000);
      await expect(this.page.getByTestId("precision-go")).toBeVisible();
      await this.page.getByTestId("precision-go").locator(".square-go").click();
      await this.page.clock.runFor(800);
    }
  }

  private async completeAuditoryMemory() {
    const { current, total } = await this.progressRange("audio-progress");
    const start = this.page.getByTestId("audio-start");
    if (await start.isVisible()) {
      await start.click();
    }
    for (let round = current; round <= total; round += 1) {
      await this.page.clock.runFor(15_000);
      const input = this.page.locator('input[data-testid="audio-input"]');
      await expect(input).toBeVisible();
      await input.fill("not-a-tone");
      await this.page.getByTestId("audio-submit").click();
      await this.page.clock.runFor(1_500);
    }
  }

  private async completeDecisionMaking() {
    const { current, total } = await this.progressRange("decision-progress");
    for (let round = current; round <= total; round += 1) {
      await expect(this.page.getByTestId("decision-scenario")).toBeVisible();
      await this.page.getByTestId("decision-options").getByRole("button").first().click();
      await this.page.clock.runFor(2_000);
    }
  }

  private async completeMindfulBreathing() {
    await this.page.clock.runFor("10:00");
    await expect(this.page.getByTestId("breathing-reflection")).toBeVisible();
    await this.page.getByTestId("breathing-submit").click();
    await this.page.clock.runFor("02:00");
    await expect(this.page.getByTestId("breathing-reflection")).toBeVisible();
    await this.page.getByTestId("breathing-submit").click();
  }

  private async completeBodyScan() {
    const start = this.page.getByTestId("scan-start");
    if (await start.isVisible()) {
      await start.click();
    }
    await this.page.clock.runFor("20:00");
    await expect(this.page.getByTestId("scan-reflection")).toBeVisible();
    await this.page.getByTestId("scan-complete").click();
  }

  private async completeTaskNormally(slug: BrainDailyTaskSlug) {
    switch (slug) {
      case "visual-n-back": await this.completeNBack(); break;
      case "stroop": await this.completeStroop(); break;
      case "schulte-table": await this.completeSchulte(); break;
      case "visual-search": await this.completeVisualSearch(); break;
      case "delayed-recall": await this.completeDelayedRecall(); break;
      case "digit-span": await this.completeDigitSpan(); break;
      case "dual-task": await this.completeDualTask(); break;
      case "word-fluency": await this.completeWordFluency(); break;
      case "face-recognition": await this.completeFaceRecognition(); break;
      case "precision-reaction": await this.completePrecisionReaction(); break;
      case "auditory-memory": await this.completeAuditoryMemory(); break;
      case "decision-making": await this.completeDecisionMaking(); break;
      case "mindful-breathing": await this.completeMindfulBreathing(); break;
      case "body-scan": await this.completeBodyScan(); break;
    }
  }

  /** Complete whatever task is currently mounted through its normal protocol. */
  async completeCurrentTask() {
    await expect(this.trainingPanel).toBeVisible();
    const before = (await this.page.getByTestId("session-progress").textContent()) ?? "";
    const slug = await this.currentTaskSlug();

    await this.completeTaskNormally(slug);

    // The API path advances asynchronously after submitting trials; wait for the
    // plan to advance (progress changes) or the session to complete before
    // returning, so the next iteration never re-targets the same task.
    await expect
      .poll(
        async () => {
          if (await this.sessionComplete.isVisible()) {
            return true;
          }
          const now = (await this.page.getByTestId("session-progress").textContent()) ?? "";
          return now !== before;
        },
        { timeout: 10_000, intervals: [200, 500, 1000] },
      )
      .toBe(true);

    return slug;
  }

  async completeAllTasks() {
    for (let index = 0; index < 14; index += 1) {
      if (await this.sessionComplete.isVisible()) {
        break;
      }
      await this.completeCurrentTask();
    }
    await expect(this.sessionComplete).toBeVisible();
  }

  /** FR-6: pause the in-progress session (flushes mid-task trials) and return
   * to the Today screen. */
  async pauseSession() {
    await this.page.getByTestId("session-pause").click();
    await expect(this.page.getByRole("heading", { name: "今日训练" })).toBeVisible();
  }

  /** Complete tasks until the Stroop task is mounted (FR-6 trial-level resume). */
  async advanceToStroop(maxSteps = 6) {
    for (let step = 0; step < maxSteps; step += 1) {
      if (await this.page.getByTestId("stroop-task").isVisible()) {
        return;
      }
      await this.completeCurrentTask();
    }
    throw new Error("Stroop task was not reached within the step budget");
  }

  async openTab(tab: "today" | "session" | "progress" | "settings") {
    await this.page.getByTestId(`nav-${tab}`).click();
  }
}
