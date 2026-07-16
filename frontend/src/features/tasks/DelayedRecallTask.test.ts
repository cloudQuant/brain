import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Rng } from "../../task-runtime/tasks/delayed-recall";
import type { TrialRecord } from "../../task-runtime/types";
import DelayedRecallTask from "./DelayedRecallTask.vue";

function sequenceRng(values: number[]): Rng {
  let index = 0;
  return () => {
    const value = values[index % values.length] as number;
    index += 1;
    return value;
  };
}

function mountDelayedRecall(
  config: { items: number; delayMinutes: number },
  clock: () => number,
  rng?: Rng,
) {
  return mount(DelayedRecallTask, { props: { config, clock, rng } });
}

function emittedTrials(wrapper: ReturnType<typeof mountDelayedRecall>): TrialRecord[] {
  const events = wrapper.emitted<TrialRecord[]>("trial");
  return (events ?? []).map((event) => event[0]);
}

async function selectTargets(wrapper: ReturnType<typeof mountDelayedRecall>) {
  for (const target of wrapper.findAll('[data-testid="delayed-recall-target-option"]')) {
    await target.trigger("click");
  }
}

afterEach(() => {
  vi.useRealTimers();
});

describe("DelayedRecallTask", () => {
  it("shows the configured number of study words before starting the delay", () => {
    let now = 0;
    const wrapper = mountDelayedRecall({ items: 3, delayMinutes: 3 }, () => now);

    expect(wrapper.find('[data-testid="delayed-recall-study"]').exists()).toBe(true);
    expect(wrapper.findAll('[data-testid^="delayed-recall-study-word-"]')).toHaveLength(3);
  });

  it("records selected recall items, actual delay, and reaction time", async () => {
    let now = 100;
    const wrapper = mountDelayedRecall({ items: 3, delayMinutes: 3 }, () => now, sequenceRng([0.2]));

    await wrapper.find('[data-testid="delayed-recall-start-delay"]').trigger("click");
    now += 500;
    await wrapper.find('[data-testid="delayed-recall-begin-recall"]').trigger("click");
    await selectTargets(wrapper);
    now += 300;
    await wrapper.find('[data-testid="delayed-recall-submit"]').trigger("click");

    const trials = emittedTrials(wrapper);
    expect(trials).toHaveLength(1);
    expect(trials[0]!.correct).toBe(true);
    expect(trials[0]!.reactionMs).toBe(300);
    expect(trials[0]!.stimulus).toMatchObject({ plannedDelayMinutes: 3, actualDelayMs: 500 });
  });

  it("automatically moves to recall after the configured delay", async () => {
    vi.useFakeTimers();
    let now = 0;
    const wrapper = mountDelayedRecall({ items: 3, delayMinutes: 1 }, () => now);

    await wrapper.find('[data-testid="delayed-recall-start-delay"]').trigger("click");
    now = 60_000;
    await vi.advanceTimersByTimeAsync(60_000);

    expect(wrapper.find('[data-testid="delayed-recall-options"]').exists()).toBe(true);
  });

  it("emits completion after submitting the recall response", async () => {
    let now = 0;
    const wrapper = mountDelayedRecall({ items: 3, delayMinutes: 3 }, () => now);

    await wrapper.find('[data-testid="delayed-recall-start-delay"]').trigger("click");
    await wrapper.find('[data-testid="delayed-recall-begin-recall"]').trigger("click");
    await selectTargets(wrapper);
    await wrapper.find('[data-testid="delayed-recall-submit"]').trigger("click");

    const complete = wrapper.emitted<TrialRecord[][]>("complete");
    expect(complete).toHaveLength(1);
    expect(complete![0][0]).toHaveLength(1);
  });
});
