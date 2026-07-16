import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import { buildLocalDailyPlan } from "../today/plan";
import type { TrialRecord } from "../../task-runtime/types";
import DecisionMakingTask from "./DecisionMakingTask.vue";

function plannedConfig(difficultyLevel: number): Record<string, unknown> {
  const plan = buildLocalDailyPlan({
    lightMode: false,
    difficultyLevel,
    planDate: "2026-07-16",
    selectedTaskSlugs: ["decision-making"],
  });
  return plan.items.find((item) => item.taskSlug === "decision-making")!.config;
}

afterEach(() => {
  vi.useRealTimers();
});

describe("DecisionMakingTask", () => {
  it.each([
    { difficultyLevel: 2, expectedTrials: 6 },
    { difficultyLevel: 4, expectedTrials: 8 },
  ])(
    "finishes every trial from the real $expectedTrials-trial plan without exhausting scenarios",
    async ({ difficultyLevel, expectedTrials }) => {
      vi.useFakeTimers();
      const config = plannedConfig(difficultyLevel);
      expect(config.trials).toBe(expectedTrials);

      const wrapper = mount(DecisionMakingTask, { props: { config } });

      for (let index = 0; index < expectedTrials; index += 1) {
        expect(wrapper.find('[data-testid="decision-scenario"]').exists()).toBe(true);
        const options = wrapper.findAll('[data-testid="decision-options"] button');
        expect(options).toHaveLength(4);
        await options[0]!.trigger("click");
        await vi.advanceTimersByTimeAsync(2_000);
      }

      const emittedTrials = (wrapper.emitted<TrialRecord[]>("trial") ?? []).map((event) => event[0]);
      expect(emittedTrials).toHaveLength(expectedTrials);
      expect(emittedTrials.map((trial) => trial.trialIndex)).toEqual(
        Array.from({ length: expectedTrials }, (_, index) => index + 1),
      );

      const complete = wrapper.emitted<TrialRecord[][]>("complete");
      expect(complete).toHaveLength(1);
      expect(complete![0]![0]).toHaveLength(expectedTrials);
      wrapper.unmount();
    },
  );

  it("emits skip without completing when the user pauses and returns", async () => {
    const wrapper = mount(DecisionMakingTask, {
      props: { config: plannedConfig(2) },
    });

    await wrapper.find('[data-testid="decision-end-early"]').trigger("click");

    expect(wrapper.emitted("skip")).toHaveLength(1);
    expect(wrapper.emitted("complete")).toBeUndefined();
    expect(wrapper.find('[data-testid="decision-end-early"]').exists()).toBe(false);
    wrapper.unmount();
  });
});
