import { todayDate } from "../../shared/persistence";
import { taskRegistry } from "../../task-runtime/registry";
import type { DailyPlan, DailyPlanItem, TaskMetadata } from "../../task-runtime/types";

export const DAILY_PLAN_POLICY_VERSION = "daily-rotation-v1";

export interface BuildDailyPlanOptions {
  lightMode: boolean;
  /** User-selected difficulty level (1-5). Defaults to 2 (middle school). */
  difficultyLevel?: number;
  /** Enables deterministic tests and keeps local/API rotation aligned for a date. */
  planDate?: string;
  /** An optional pre-session subset, normalized to catalog order. */
  selectedTaskSlugs?: string[];
}

export function buildLocalDailyPlan(options: BuildDailyPlanOptions): DailyPlan {
  const { lightMode, difficultyLevel = 2, planDate = todayDate(), selectedTaskSlugs } = options;
  const selectedTasks = selectedTaskSlugs !== undefined
    ? normalizeSelectedTasks(selectedTaskSlugs)
    : rotatingTasks(planDate, lightMode);
  const items = selectedTasks.map((task, index) => toPlanItem(task, index + 1, lightMode, difficultyLevel));
  const estimatedMinutes = items.reduce((total, item) => total + item.estimatedMinutes, 0);

  return {
    id: `local-plan-${planDate}`,
    planDate,
    status: "ready",
    estimatedMinutes,
    items,
  };
}

function normalizeSelectedTasks(selectedTaskSlugs: string[]): TaskMetadata[] {
  if (selectedTaskSlugs.length === 0) {
    throw new Error("selectedTaskSlugs must contain at least one task");
  }
  if (new Set(selectedTaskSlugs).size !== selectedTaskSlugs.length) {
    throw new Error("selectedTaskSlugs must not contain duplicates");
  }

  const knownSlugs = new Set(taskRegistry.map((task) => task.slug));
  if (selectedTaskSlugs.some((slug) => !knownSlugs.has(slug))) {
    throw new Error("selectedTaskSlugs contains an unknown task");
  }
  return taskRegistry.filter((task) => selectedTaskSlugs.includes(task.slug));
}

function rotatingTasks(planDate: string, lightMode: boolean): TaskMetadata[] {
  const start = dayOffset(planDate) % taskRegistry.length;
  const rotated = taskRegistry.map((_, offset) => taskRegistry[(start + offset) % taskRegistry.length]);
  const selected = rotated.slice(0, 3);

  while (!lightMode && selected.length < 4 && selected.reduce((sum, task) => sum + task.defaultMinutes, 0) < 10) {
    selected.push(rotated[selected.length]);
  }
  return selected;
}

function dayOffset(planDate: string): number {
  const [year, month, day] = planDate.split("-").map(Number);
  return Math.floor((Date.UTC(year, month - 1, day) - Date.UTC(1970, 0, 1)) / 86_400_000);
}

function toPlanItem(task: TaskMetadata, sequence: number, lightMode: boolean, difficultyLevel: number): DailyPlanItem {
  // Combine user difficulty with task's default difficulty
  const combinedLevel = Math.max(1, Math.min(5, difficultyLevel + task.defaultDifficulty - 3));

  return {
    id: `local-plan-item-${task.slug}`,
    sequence,
    taskSlug: task.slug,
    taskVersion: task.version,
    domain: task.domain,
    estimatedMinutes: lightMode ? Math.min(task.defaultMinutes, 2) : task.defaultMinutes,
    config: {
      ...defaultTaskConfig(task.slug, lightMode, combinedLevel),
      plan_policy_version: DAILY_PLAN_POLICY_VERSION,
    },
  };
}

function defaultTaskConfig(slug: string, lightMode: boolean, combinedLevel: number): Record<string, unknown> {
  if (slug === "visual-n-back") {
    return { n: Math.min(combinedLevel, 3), trials: lightMode ? 12 : 20 };
  }
  if (slug === "stroop") {
    return { trials: lightMode ? 12 : 16 + (combinedLevel - 2) * 2, colorBlindMode: true };
  }
  if (slug === "schulte-table") {
    return { gridSize: Math.max(3, Math.min(5, 2 + combinedLevel)) };
  }
  if (slug === "visual-search") {
    return { displayMs: Math.max(400, 900 - (combinedLevel - 2) * 100), distractors: 4 };
  }
  if (slug === "delayed-recall") {
    return { items: Math.min(9, 5 + (combinedLevel - 1)), delayMinutes: 3 };
  }
  if (slug === "digit-span") {
    return { startLength: 1 + combinedLevel, maxRounds: 2 + combinedLevel, encodingMs: Math.max(1500, 3500 - combinedLevel * 400) };
  }
  if (slug === "dual-task") {
    return { walkMin: 0.2 + combinedLevel * 0.15, walkMax: 0.5 + combinedLevel * 0.2, targetWindow: Math.max(6, 18 - combinedLevel * 2), trials: 6 + combinedLevel * 2 };
  }
  if (slug === "word-fluency") {
    return { timeLimit: Math.max(20, 50 - combinedLevel * 6), minWords: 2 + combinedLevel, rounds: 3 + Math.floor(combinedLevel / 2) };
  }
  if (slug === "face-recognition") {
    return { studyCount: 2 + combinedLevel, studyMs: Math.max(2000, 4500 - combinedLevel * 500), testTrials: 6 + combinedLevel * 2 };
  }
  if (slug === "precision-reaction") {
    return { targetMs: Math.max(600, 1800 - combinedLevel * 250), windowMs: Math.max(200, 600 - combinedLevel * 80), trials: 6 + combinedLevel * 2 };
  }
  if (slug === "auditory-memory") {
    return { startLength: 1 + combinedLevel, maxRounds: 3 + combinedLevel, toneMs: Math.max(400, 900 - combinedLevel * 100) };
  }
  if (slug === "decision-making") {
    return { trials: 3 + combinedLevel, timeLimitSec: combinedLevel >= 3 ? 35 - combinedLevel * 5 : 0 };
  }
  if (slug === "mindful-breathing") {
    return { guidedCycles: 3 + combinedLevel, freeSeconds: 30 + combinedLevel * 15 };
  }
  if (slug === "body-scan") {
    return { partsCount: Math.min(19, 8 + combinedLevel * 3), secondsPerPart: Math.max(8, 22 - combinedLevel * 3), scanRounds: combinedLevel >= 3 ? 2 : 1 };
  }
  return { level: combinedLevel };
}
