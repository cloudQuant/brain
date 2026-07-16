import { describe, expect, it } from "vitest";
import { taskRegistry, taskBySlug, filterTasksByStatus } from "./registry";
import { getTaskComponent, isTaskImplemented } from "./task-components";

describe("task completeness", () => {
  it("all 14 tasks are registered", () => {
    expect(taskRegistry.length).toBe(14);
  });

  it("all tasks can be resolved by slug", () => {
    for (const task of taskRegistry) {
      const resolved = taskBySlug(task.slug);
      expect(resolved).toBeDefined();
      expect(resolved?.slug).toBe(task.slug);
    }
  });

  it("implemented tasks resolve to a component", () => {
    const implemented = filterTasksByStatus("stable");
    for (const task of implemented) {
      const component = getTaskComponent(task.slug);
      expect(component).toBeDefined();
    }
  });

  it("experimental tasks resolve to their components", () => {
    const experimental = filterTasksByStatus("experimental");
    for (const task of experimental) {
      const component = getTaskComponent(task.slug);
      expect(component).toBeDefined();
      // All experimental tasks are now implemented
      const isImpl = isTaskImplemented(task.slug);
      expect(isImpl).toBe(true);
    }
  });

  it("every task has a difficulty level between 1 and 5", () => {
    for (const task of taskRegistry) {
      expect(task.defaultDifficulty).toBeGreaterThanOrEqual(1);
      expect(task.defaultDifficulty).toBeLessThanOrEqual(5);
    }
  });

  it("difficulty levels are distributed across tasks", () => {
    const difficulties = taskRegistry.map(t => t.defaultDifficulty);
    expect(difficulties).toContain(1); // 小学
    expect(difficulties).toContain(2); // 中学
    expect(difficulties).toContain(3); // 高中
  });
});
