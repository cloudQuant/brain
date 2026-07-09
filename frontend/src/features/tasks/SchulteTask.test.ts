import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import type { TrialRecord } from "../../task-runtime/types";
import SchulteTask from "./SchulteTask.vue";

function mountSchulte(gridSize: number, clock: () => number) {
  return mount(SchulteTask, { props: { config: { gridSize }, clock } });
}

function emittedTrials(wrapper: ReturnType<typeof mountSchulte>): TrialRecord[] {
  const events = wrapper.emitted<TrialRecord[]>("trial");
  return (events ?? []).map((event) => event[0]);
}

async function clickCells(wrapper: ReturnType<typeof mountSchulte>, values: number[]) {
  for (const value of values) {
    await wrapper.find(`[data-testid="schulte-cell-${value}"]`).trigger("click");
  }
}

describe("SchulteTask", () => {
  it("renders a gridSize x gridSize grid of unique cells", () => {
    let now = 0;
    const wrapper = mountSchulte(3, () => now);

    const cells = wrapper.findAll('[data-testid^="schulte-cell-"]');
    expect(cells).toHaveLength(9);
    const values = cells.map((cell) => Number(cell.text()));
    expect(values.sort((a, b) => a - b)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9]);
  });

  it("records a correct trial when clicking the next number in order", async () => {
    let now = 0;
    const wrapper = mountSchulte(3, () => now);

    now += 300;
    await wrapper.find('[data-testid="schulte-cell-1"]').trigger("click");

    const trials = emittedTrials(wrapper);
    expect(trials).toHaveLength(1);
    expect(trials[0]!.correct).toBe(true);
    expect(trials[0]!.reactionMs).toBe(300);
  });

  it("records an incorrect trial and does not advance on a wrong click", async () => {
    let now = 0;
    const wrapper = mountSchulte(3, () => now);

    await wrapper.find('[data-testid="schulte-cell-5"]').trigger("click");

    const trials = emittedTrials(wrapper);
    expect(trials[0]!.correct).toBe(false);
    expect(wrapper.find('[data-testid="schulte-feedback-wrong"]').exists()).toBe(true);
    // Progress should not have advanced past 0 found.
    expect(wrapper.find('[data-testid="schulte-progress"]').text()).toContain("已找到 0 / 9");
  });

  it("emits complete after clicking all cells in order", async () => {
    let now = 0;
    const wrapper = mountSchulte(3, () => now);

    await clickCells(wrapper, [1, 2, 3, 4, 5, 6, 7, 8, 9]);

    const complete = wrapper.emitted<TrialRecord[][]>("complete");
    expect(complete).toHaveLength(1);
    expect(complete![0][0]).toHaveLength(9);
    // All recorded trials were correct (in-order clicks).
    expect(emittedTrials(wrapper).every((trial) => trial.correct)).toBe(true);
  });

  it("end-early emits complete with the trials collected so far", async () => {
    let now = 0;
    const wrapper = mountSchulte(4, () => now);

    await wrapper.find('[data-testid="schulte-cell-1"]').trigger("click");
    await wrapper.find('[data-testid="schulte-end-early"]').trigger("click");

    const complete = wrapper.emitted<TrialRecord[][]>("complete");
    expect(complete).toHaveLength(1);
    expect(complete![0][0]).toHaveLength(1);
  });
});
