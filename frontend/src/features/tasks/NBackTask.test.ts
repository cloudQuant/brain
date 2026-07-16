import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import type { Rng } from "../../task-runtime/tasks/nback";
import type { TrialRecord } from "../../task-runtime/types";
import NBackTask from "./NBackTask.vue";

function sequenceRng(values: number[]): Rng {
  let index = 0;
  return () => {
    const value = values[index % values.length] as number;
    index += 1;
    return value;
  };
}

function mountNBack(
  config: { n: number; trials: number },
  clock: () => number,
  rng?: Rng,
  resumeOffset?: number,
) {
  return mount(NBackTask, { props: { config, clock, rng, resumeOffset } });
}

function emittedTrials(wrapper: ReturnType<typeof mountNBack>): TrialRecord[] {
  const events = wrapper.emitted<TrialRecord[]>("trial");
  return (events ?? []).map((event) => event[0]);
}

describe("NBackTask", () => {
  it("renders a 3 by 3 position board and the configured progress", () => {
    let now = 0;
    const wrapper = mountNBack({ n: 2, trials: 4 }, () => now);

    expect(wrapper.find('[data-testid="nback-task"]').exists()).toBe(true);
    expect(wrapper.findAll('[data-testid^="nback-cell-"]')).toHaveLength(9);
    expect(wrapper.find('[data-testid="nback-progress"]').text()).toContain("1 / 4");
  });

  it("records the response, expected-match decision, and monotonic reaction time", async () => {
    let now = 100;
    const wrapper = mountNBack({ n: 1, trials: 3 }, () => now, sequenceRng([0, 0, 0]));

    now += 240;
    await wrapper.find('[data-testid="nback-response-no"]').trigger("click");

    const trials = emittedTrials(wrapper);
    expect(trials).toHaveLength(1);
    expect(trials[0]!.correct).toBe(true); // First N-back trial is necessarily a non-match.
    expect(trials[0]!.reactionMs).toBe(240);
    expect(trials[0]!.stimulus).toMatchObject({ n: 1, targetType: "position" });
  });

  it("finishes after the remaining configured trials and ignores later responses", async () => {
    let now = 0;
    const wrapper = mountNBack({ n: 1, trials: 2 }, () => now, sequenceRng([0, 0]));

    await wrapper.find('[data-testid="nback-response-no"]').trigger("click");
    await wrapper.find('[data-testid="nback-response-yes"]').trigger("click");

    const complete = wrapper.emitted<TrialRecord[][]>("complete");
    expect(complete).toHaveLength(1);
    expect(complete![0][0]).toHaveLength(2);
    await wrapper.find('[data-testid="nback-response-yes"]').trigger("click");
    expect(emittedTrials(wrapper)).toHaveLength(2);
  });

  it("continues trial indexes from a resumed cloud session", async () => {
    let now = 0;
    const wrapper = mountNBack({ n: 1, trials: 4 }, () => now, sequenceRng([0, 1, 2, 3]), 2);

    expect(wrapper.find('[data-testid="nback-progress"]').text()).toContain("3 / 4");
    await wrapper.find('[data-testid="nback-response-no"]').trigger("click");
    await wrapper.find('[data-testid="nback-response-no"]').trigger("click");

    expect(emittedTrials(wrapper).map((trial) => trial.trialIndex)).toEqual([3, 4]);
    expect(wrapper.emitted<TrialRecord[][]>("complete")).toHaveLength(1);
  });
});
