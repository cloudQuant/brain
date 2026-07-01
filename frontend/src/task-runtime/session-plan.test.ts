import { buildLocalDailyPlan } from "../features/today/plan";
import { taskRegistry } from "./registry";

describe("task registry", () => {
  it("covers the MVP cognitive domains", () => {
    const domains = new Set(taskRegistry.map((task) => task.domain));

    expect(domains).toEqual(
      new Set(["working_memory", "attention_control", "processing_speed", "delayed_recall"]),
    );
    expect(taskRegistry.map((task) => task.slug)).toContain("visual-n-back");
    expect(taskRegistry.map((task) => task.slug)).toContain("stroop");
    expect(taskRegistry.map((task) => task.slug)).toContain("schulte-table");
    expect(taskRegistry.map((task) => task.slug)).toContain("visual-search");
    expect(taskRegistry.map((task) => task.slug)).toContain("delayed-recall");
  });
});

describe("local daily plan", () => {
  it("builds a 10-15 minute plan with ordered items", () => {
    const plan = buildLocalDailyPlan({ lightMode: false });

    expect(plan.estimatedMinutes).toBeGreaterThanOrEqual(10);
    expect(plan.estimatedMinutes).toBeLessThanOrEqual(15);
    expect(plan.items).toHaveLength(5);
    expect(plan.items.map((item) => item.sequence)).toEqual([1, 2, 3, 4, 5]);
  });

  it("keeps light mode shorter without dropping below a useful session", () => {
    const normal = buildLocalDailyPlan({ lightMode: false });
    const light = buildLocalDailyPlan({ lightMode: true });

    expect(light.estimatedMinutes).toBeLessThan(normal.estimatedMinutes);
    expect(light.estimatedMinutes).toBeGreaterThanOrEqual(8);
  });
});
