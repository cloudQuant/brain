import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { TrialRecord } from "../../task-runtime/types";
import PrecisionReactionTask from "./PrecisionReactionTask.vue";

afterEach(() => {
  vi.clearAllTimers();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("PrecisionReactionTask", () => {
  it("measures reaction time from target appearance, excluding the pre-stimulus delay", async () => {
    vi.useFakeTimers();
    vi.spyOn(Math, "random").mockReturnValue(0);
    let now = 10_000;
    const wrapper = mount(PrecisionReactionTask, {
      props: {
        config: { targetMs: 300, windowMs: 50, trials: 1 },
        clock: () => now,
      },
    });

    await vi.advanceTimersByTimeAsync(1_499);
    expect(wrapper.find('[data-testid="precision-waiting"]').exists()).toBe(true);

    now = 11_500;
    await vi.advanceTimersByTimeAsync(1);
    expect(wrapper.find('[data-testid="precision-go"]').exists()).toBe(true);

    now = 11_800;
    await wrapper.find('[data-testid="precision-target"]').trigger("mousedown");
    expect(wrapper.find('[data-testid="precision-feedback"]').text()).toContain("300 ms");

    const emittedTrials = (wrapper.emitted<TrialRecord[]>("trial") ?? []).map((event) => event[0]);
    expect(emittedTrials).toHaveLength(1);
    expect(emittedTrials[0]).toMatchObject({
      stimulus: { targetMs: 300, preStimulusDelayMs: 1_500 },
      response: { pressedAt: 300 },
      reactionMs: 300,
      correct: true,
    });

    await vi.advanceTimersByTimeAsync(800);
    const complete = wrapper.emitted<TrialRecord[][]>("complete");
    expect(complete).toHaveLength(1);
    expect(complete![0]![0]).toEqual(emittedTrials);
    wrapper.unmount();
  });

  it("exposes the target as a keyboard-operable accessible button", async () => {
    vi.useFakeTimers();
    vi.spyOn(Math, "random").mockReturnValue(0);
    let now = 0;
    const wrapper = mount(PrecisionReactionTask, {
      props: {
        config: { targetMs: 100, windowMs: 50, trials: 1 },
        clock: () => now,
      },
    });

    await vi.advanceTimersByTimeAsync(1_500);
    const target = wrapper.find('[data-testid="precision-target"]');
    expect(target.element.tagName).toBe("BUTTON");
    expect(target.attributes("aria-label")).toBeTruthy();

    now = 100;
    await target.trigger("keydown", { key: "Enter" });
    expect(wrapper.find('[data-testid="precision-feedback"]').exists()).toBe(true);
    wrapper.unmount();
  });

  it("clears the pending pre-stimulus timer when unmounted", () => {
    vi.useFakeTimers();
    vi.spyOn(Math, "random").mockReturnValue(0);
    const wrapper = mount(PrecisionReactionTask, {
      props: { config: { targetMs: 300, windowMs: 50, trials: 1 } },
    });

    expect(vi.getTimerCount()).toBe(1);
    wrapper.unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("emits skip without completing when the user pauses and returns", async () => {
    vi.useFakeTimers();
    vi.spyOn(Math, "random").mockReturnValue(0);
    const wrapper = mount(PrecisionReactionTask, {
      props: { config: { targetMs: 300, windowMs: 50, trials: 1 } },
    });

    await wrapper.find('[data-testid="precision-end-early"]').trigger("click");

    expect(wrapper.emitted("skip")).toHaveLength(1);
    expect(wrapper.emitted("complete")).toBeUndefined();
    expect(wrapper.find('[data-testid="precision-end-early"]').exists()).toBe(false);
    expect(vi.getTimerCount()).toBe(0);
    wrapper.unmount();
  });
});
