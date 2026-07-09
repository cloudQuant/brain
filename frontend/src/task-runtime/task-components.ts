import type { Component } from "vue";

import PlaceholderTask from "../features/tasks/PlaceholderTask.vue";
import SchulteTask from "../features/tasks/SchulteTask.vue";
import StroopTask from "../features/tasks/StroopTask.vue";

/**
 * Registry of implemented task components keyed by task slug (AD-4 task plugin
 * boundary). Slugs absent here render the PlaceholderTask, so the daily plan
 * keeps its shape while unimplemented tasks are honestly marked.
 */
export const taskComponents: Record<string, Component> = {
  stroop: StroopTask,
  "schulte-table": SchulteTask,
};

export function getTaskComponent(slug: string): Component {
  return taskComponents[slug] ?? PlaceholderTask;
}

export function isTaskImplemented(slug: string): boolean {
  return slug in taskComponents;
}
