import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import type { Rng } from "../../task-runtime/tasks/stroop";
import type { TrialRecord } from "../../task-runtime/types";
import StroopTask from "./StroopTask.vue";

interface StroopConfig {
  trials: number;
  colorBlindMode?: boolean;
}

function mountStroop(config: StroopConfig, clock: () => number, rng?: Rng) {
  return mount(StroopTask, { props: rng ? { config, clock, rng } : { config, clock } });
}

function sequenceRng(values: number[]): Rng {
  let index = 0;
  return () => {
    const value = values[index % values.length] as number;
    index += 1;
    return value;
  };
}

function emittedTrials(wrapper: ReturnType<typeof mountStroop>): TrialRecord[] {
  const events = wrapper.emitted<TrialRecord[]>("trial");
  return (events ?? []).map((event) => event[0]);
}

describe("StroopTask", () => {
  it("renders the stimulus and four response buttons", () => {
    let now = 0;
    const wrapper = mountStroop({ trials: 3, colorBlindMode: true }, () => now);

    expect(wrapper.find('[data-testid="stroop-stimulus"]').exists()).toBe(true);
    expect(wrapper.findAll('[data-testid^="stroop-response-"]')).toHaveLength(4);
    expect(wrapper.find('[data-testid="stroop-progress"]').text()).toContain("1 / 3");
  });

  it("emits a trial with a real reaction time on response", async () => {
    let now = 1000;
    const wrapper = mountStroop({ trials: 3 }, () => now);

    now += 250;
    await wrapper.find('[data-testid="stroop-response-red"]').trigger("click");

    const trials = emittedTrials(wrapper);
    expect(trials).toHaveLength(1);
    expect(trials[0]!.reactionMs).toBe(250);
    expect(typeof trials[0]!.correct).toBe("boolean");
  });

  it("emits complete after the configured number of trials", async () => {
    let now = 0;
    const wrapper = mountStroop({ trials: 3 }, () => now);

    for (let i = 0; i < 3; i += 1) {
      await wrapper.find('[data-testid="stroop-response-blue"]').trigger("click");
    }

    const complete = wrapper.emitted<TrialRecord[][]>("complete");
    expect(complete).toHaveLength(1);
    expect(complete![0][0]).toHaveLength(3);
    // No further trials accepted after completion.
    await wrapper.find('[data-testid="stroop-response-blue"]').trigger("click");
    expect(emittedTrials(wrapper)).toHaveLength(3);
  });

  it("end-early emits complete with whatever trials exist", async () => {
    let now = 0;
    const wrapper = mountStroop({ trials: 5 }, () => now);

    await wrapper.find('[data-testid="stroop-response-red"]').trigger("click");
    await wrapper.find('[data-testid="stroop-end-early"]').trigger("click");

    const complete = wrapper.emitted<TrialRecord[][]>("complete");
    expect(complete).toHaveLength(1);
    expect(complete![0][0]).toHaveLength(1);
  });

  it("records correctness relative to the ink color with a seeded stimulus", async () => {
    // RNG forces ink=blue (0.5 -> idx 2), incongruent (0.6 >= 0.4), word=red
    // (0.1 -> idx 0 of the non-blue options). Correct response is the ink: blue.
    const rng = sequenceRng([0.5, 0.6, 0.1]);
    let now = 0;
    const wrapper = mountStroop({ trials: 2 }, () => now, rng);

    await wrapper.find('[data-testid="stroop-response-blue"]').trigger("click");
    expect(emittedTrials(wrapper)[0]!.correct).toBe(true);

    // The cycling RNG reproduces the same stimulus; green is wrong (ink is blue).
    await wrapper.find('[data-testid="stroop-response-green"]').trigger("click");
    expect(emittedTrials(wrapper)[1]!.correct).toBe(false);
  });
});
