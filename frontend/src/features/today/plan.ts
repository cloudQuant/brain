import { todayDate } from "../../shared/persistence";
import { taskRegistry } from "../../task-runtime/registry";
import type { DailyPlan, DailyPlanItem, TaskMetadata } from "../../task-runtime/types";

export interface BuildDailyPlanOptions {
  lightMode: boolean;
}

export function buildLocalDailyPlan(options: BuildDailyPlanOptions): DailyPlan {
  const stableTasks = taskRegistry.filter((task) => task.status === "stable");
  const items = stableTasks.map((task, index) => toPlanItem(task, index + 1, options.lightMode));
  const estimatedMinutes = items.reduce((total, item) => total + item.estimatedMinutes, 0);

  return {
    id: `local-plan-${todayDate()}`,
    planDate: todayDate(),
    status: "ready",
    estimatedMinutes,
    items,
  };
}

function toPlanItem(task: TaskMetadata, sequence: number, lightMode: boolean): DailyPlanItem {
  return {
    id: `local-plan-item-${task.slug}`,
    sequence,
    taskSlug: task.slug,
    taskVersion: task.version,
    domain: task.domain,
    estimatedMinutes: lightMode ? Math.min(task.defaultMinutes, 2) : task.defaultMinutes,
    config: defaultTaskConfig(task.slug, lightMode),
  };
}

function defaultTaskConfig(slug: string, lightMode: boolean): Record<string, unknown> {
  if (slug === "visual-n-back") {
    return { n: lightMode ? 1 : 2, trials: lightMode ? 12 : 20 };
  }
  if (slug === "stroop") {
    return { trials: lightMode ? 16 : 24, colorBlindMode: true };
  }
  if (slug === "schulte-table") {
    return { gridSize: lightMode ? 3 : 4 };
  }
  if (slug === "visual-search") {
    return { displayMs: lightMode ? 900 : 700, distractors: 4 };
  }
  if (slug === "delayed-recall") {
    return { items: lightMode ? 5 : 7, delayMinutes: 3 };
  }
  return { level: lightMode ? 1 : 2 };
}
