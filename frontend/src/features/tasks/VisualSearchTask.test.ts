import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Rng } from "../../task-runtime/tasks/visual-search";
import type { TrialRecord } from "../../task-runtime/types";
import VisualSearchTask from "./VisualSearchTask.vue";

function sequenceRng(values: number[]): Rng {
  let index = 0;
  return () => {
    const value = values[index % values.length] as number;
    index += 1;
    return value;
  };
}

function mountVisualSearch(
  config: { displayMs: number; distractors: number; trials?: number },
  clock: () => number,
  rng?: Rng,
) {
  return mount(VisualSearchTask, { props: { config, clock, rng } });
}

function emittedTrials(wrapper: ReturnType<typeof mountVisualSearch>): TrialRecord[] {
  const events = wrapper.emitted<TrialRecord[]>("trial");
  return (events ?? []).map((event) => event[0]);
}

afterEach(() => {
  vi.useRealTimers();
});

describe("VisualSearchTask", () => {
  it("shows a start control, then renders one target and its distractors", async () => {
    let now = 0;
    const wrapper = mountVisualSearch({ displayMs: 800, distractors: 4 }, () => now, sequenceRng([0.4]));

    expect(wrapper.find('[data-testid="visual-search-start"]').exists()).toBe(true);
    await wrapper.find('[data-testid="visual-search-start"]').trigger("click");

    expect(wrapper.findAll('[data-testid^="visual-search-cell-"]')).toHaveLength(4);
    expect(wrapper.find('[data-testid="visual-search-target"]').exists()).toBe(true);
  });

  it("records a correct target click with the reaction time and location", async () => {
    let now = 100;
    const wrapper = mountVisualSearch({ displayMs: 800, distractors: 4 }, () => now, sequenceRng([0.4]));

    await wrapper.find('[data-testid="visual-search-start"]').trigger("click");
    now += 220;
    await wrapper.find('[data-testid="visual-search-target"]').trigger("click");

    const trials = emittedTrials(wrapper);
    expect(trials).toHaveLength(1);
    expect(trials[0]!.correct).toBe(true);
    expect(trials[0]!.reactionMs).toBe(220);
    expect(trials[0]!.stimulus).toMatchObject({ distractorCount: 4, targetIndex: 2 });
  });

  it("records an incorrect distractor click", async () => {
    let now = 0;
    const wrapper = mountVisualSearch({ displayMs: 800, distractors: 4 }, () => now, sequenceRng([0.4]));

    await wrapper.find('[data-testid="visual-search-start"]').trigger("click");
    await wrapper.find('[data-testid="visual-search-cell-0"]').trigger("click");

    expect(emittedTrials(wrapper)[0]!.correct).toBe(false);
  });

  it("records a timed-out trial when the configured display window expires", async () => {
    vi.useFakeTimers();
    let now = 0;
    const wrapper = mountVisualSearch({ displayMs: 400, distractors: 4 }, () => now, sequenceRng([0.4]));

    await wrapper.find('[data-testid="visual-search-start"]').trigger("click");
    await vi.advanceTimersByTimeAsync(400);

    const trials = emittedTrials(wrapper);
    expect(trials).toHaveLength(1);
    expect(trials[0]!.correct).toBe(false);
    expect(trials[0]!.response).toMatchObject({ timedOut: true });
    expect(trials[0]!.reactionMs).toBe(400);
  });

  it("completes after the configured trial count", async () => {
    let now = 0;
    const wrapper = mountVisualSearch({ displayMs: 800, distractors: 4, trials: 2 }, () => now, sequenceRng([0.4]));

    for (let index = 0; index < 2; index += 1) {
      await wrapper.find('[data-testid="visual-search-start"]').trigger("click");
      await wrapper.find('[data-testid="visual-search-target"]').trigger("click");
    }

    const complete = wrapper.emitted<TrialRecord[][]>("complete");
    expect(complete).toHaveLength(1);
    expect(complete![0][0]).toHaveLength(2);
  });
});
