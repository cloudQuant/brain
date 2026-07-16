import { buildLocalDailyPlan } from "../features/today/plan";
import { taskRegistry } from "./registry";

describe("task registry", () => {
  it("keeps the complete fourteen-task catalog", () => {
    const domains = new Set(taskRegistry.map((task) => task.domain));

    // Core domains
    expect(domains).toEqual(
      new Set(["working_memory", "attention_control", "processing_speed", "delayed_recall",
               "language", "visual_spatial", "executive_function", "wellbeing_reflection"]),
    );
    expect(taskRegistry.map((task) => task.slug)).toContain("visual-n-back");
    expect(taskRegistry.map((task) => task.slug)).toContain("stroop");
    expect(taskRegistry.map((task) => task.slug)).toContain("schulte-table");
    expect(taskRegistry.map((task) => task.slug)).toContain("visual-search");
    expect(taskRegistry.map((task) => task.slug)).toContain("delayed-recall");
    // Extended tasks
    expect(taskRegistry.map((task) => task.slug)).toContain("digit-span");
    expect(taskRegistry.map((task) => task.slug)).toContain("dual-task");
    expect(taskRegistry.map((task) => task.slug)).toContain("word-fluency");
    expect(taskRegistry.map((task) => task.slug)).toContain("face-recognition");
    expect(taskRegistry.map((task) => task.slug)).toContain("precision-reaction");
    expect(taskRegistry.map((task) => task.slug)).toContain("auditory-memory");
    expect(taskRegistry.map((task) => task.slug)).toContain("decision-making");
    expect(taskRegistry.map((task) => task.slug)).toContain("mindful-breathing");
    expect(taskRegistry.map((task) => task.slug)).toContain("body-scan");
    expect(taskRegistry).toHaveLength(14);
  });
});

describe("local daily plan", () => {
  it("builds the deterministic standard rotation with matching item totals", () => {
    const plan = buildLocalDailyPlan({ lightMode: false, planDate: "1970-01-01" });

    expect(plan.items.map((item) => item.taskSlug)).toEqual([
      "visual-n-back", "stroop", "schulte-table", "visual-search",
    ]);
    expect(plan.items).toHaveLength(4);
    expect(plan.estimatedMinutes).toBe(
      plan.items.reduce((total, item) => total + item.estimatedMinutes, 0),
    );
    expect(plan.estimatedMinutes).toBeGreaterThanOrEqual(10);
    expect(plan.estimatedMinutes).toBeLessThanOrEqual(15);
    expect(plan.items.every((item) => item.config.plan_policy_version === "daily-rotation-v1")).toBe(true);
    expect(plan.items.map((item) => item.sequence)).toEqual(
      plan.items.map((_, i) => i + 1),
    );
  });

  it("covers the catalog in fourteen days and keeps light mode shorter", () => {
    const standard = buildLocalDailyPlan({ lightMode: false, planDate: "1970-01-01" });
    const light = buildLocalDailyPlan({ lightMode: true, planDate: "1970-01-01" });
    const covered = new Set(
      Array.from({ length: 14 }, (_, offset) =>
        buildLocalDailyPlan({
          lightMode: false,
          planDate: `1970-01-${String(offset + 1).padStart(2, "0")}`,
        }).items.map((item) => item.taskSlug),
      ).flat(),
    );

    expect(covered).toEqual(new Set(taskRegistry.map((task) => task.slug)));
    expect(light.items).toHaveLength(3);
    expect(light.estimatedMinutes).toBeGreaterThanOrEqual(6);
    expect(light.estimatedMinutes).toBeLessThanOrEqual(10);
    expect(light.estimatedMinutes).toBeLessThan(standard.estimatedMinutes);
  });

  it("uses twelve trials for Stroop in light mode", () => {
    const light = buildLocalDailyPlan({ lightMode: true, planDate: "1970-01-01" });

    expect(light.items.find((item) => item.taskSlug === "stroop")?.config.trials).toBe(12);
  });

  it("rejects invalid selected task slugs", () => {
    expect(() => buildLocalDailyPlan({ lightMode: false, selectedTaskSlugs: [] })).toThrow();
    expect(() => buildLocalDailyPlan({
      lightMode: false,
      selectedTaskSlugs: ["stroop", "stroop"],
    })).toThrow();
    expect(() => buildLocalDailyPlan({
      lightMode: false,
      selectedTaskSlugs: ["not-a-task"],
    })).toThrow();
  });

  it("normalizes a selected subset with catalog-default config", () => {
    const plan = buildLocalDailyPlan({
      lightMode: false,
      selectedTaskSlugs: ["decision-making", "delayed-recall"],
    });

    expect(plan.items.map((item) => item.taskSlug)).toEqual(["delayed-recall", "decision-making"]);
    expect(plan.estimatedMinutes).toBe(7);
    expect(plan.items[0].config.items).toBe(6);
    expect(plan.items[1].config.trials).toBe(6);
    expect(plan.items[1].config.timeLimitSec).toBe(20);
  });
});
