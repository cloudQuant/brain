import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import type {
  AuditoryMemoryAudioAdapter,
  AuditoryTone,
  Rng,
} from "../../task-runtime/tasks/auditory-memory";
import type { TrialRecord } from "../../task-runtime/types";
import AuditoryMemoryTask from "./AuditoryMemoryTask.vue";

function sequenceRng(values: number[]): Rng {
  let index = 0;
  return () => values[index++ % values.length]!;
}

afterEach(() => {
  vi.clearAllTimers();
  vi.useRealTimers();
});

describe("AuditoryMemoryTask", () => {
  it("plays hidden notes one by one at the configured rhythm and completes normally", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(0);
    let now = 1_000;
    const played: Array<{ tone: AuditoryTone; durationMs: number; at: number }> = [];
    const audioAdapter: AuditoryMemoryAudioAdapter = {
      playTone(tone, durationMs) {
        played.push({ tone, durationMs, at: Date.now() });
      },
      stop: vi.fn(),
    };
    const wrapper = mount(AuditoryMemoryTask, {
      props: {
        config: { startLength: 3, maxRounds: 1, toneMs: 600 },
        audioAdapter,
        rng: sequenceRng([0, 0.15, 0.3]),
        clock: () => now,
      },
    });

    expect(wrapper.find('[data-testid="audio-ready"]').exists()).toBe(true);
    expect(played).toEqual([]);
    await wrapper.find('[data-testid="audio-start"]').trigger("click");

    expect(wrapper.find('[data-testid="audio-listening"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="tone-sequence"]').exists()).toBe(false);
    expect(wrapper.text()).not.toContain("do");
    expect(wrapper.text()).not.toContain("re");
    expect(wrapper.text()).not.toContain("mi");
    expect(played).toEqual([{ tone: "do", durationMs: 450, at: 0 }]);

    await vi.advanceTimersByTimeAsync(599);
    expect(played).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1);
    expect(played[1]).toEqual({ tone: "re", durationMs: 450, at: 600 });
    await vi.advanceTimersByTimeAsync(600);
    expect(played[2]).toEqual({ tone: "mi", durationMs: 450, at: 1_200 });
    await vi.advanceTimersByTimeAsync(600);
    expect(wrapper.find('[data-testid="audio-input"]').exists()).toBe(true);

    now = 1_420;
    await wrapper.find('input[data-testid="audio-input"]').setValue("do, re, mi");
    await wrapper.find('[data-testid="audio-submit"]').trigger("click");

    const emittedTrials = (wrapper.emitted<TrialRecord[]>("trial") ?? []).map((event) => event[0]);
    expect(emittedTrials).toHaveLength(1);
    expect(emittedTrials[0]).toMatchObject({
      response: { input: "do,re,mi" },
      correct: true,
      reactionMs: 420,
    });

    await vi.advanceTimersByTimeAsync(1_500);
    const complete = wrapper.emitted<TrialRecord[][]>("complete");
    expect(complete).toHaveLength(1);
    expect(complete![0]![0]).toEqual(emittedTrials);
    wrapper.unmount();
  });

  it("stops audio and clears the playback timer when unmounted", async () => {
    vi.useFakeTimers();
    const audioAdapter: AuditoryMemoryAudioAdapter = {
      playTone: vi.fn(),
      stop: vi.fn(),
    };
    const wrapper = mount(AuditoryMemoryTask, {
      props: {
        config: { startLength: 3, maxRounds: 2, toneMs: 600 },
        audioAdapter,
        rng: sequenceRng([0]),
      },
    });

    await wrapper.find('[data-testid="audio-start"]').trigger("click");
    expect(audioAdapter.playTone).toHaveBeenCalledOnce();
    expect(vi.getTimerCount()).toBe(1);

    wrapper.unmount();
    expect(audioAdapter.stop).toHaveBeenCalledOnce();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("emits skip without completing when the user pauses and returns", async () => {
    const audioAdapter: AuditoryMemoryAudioAdapter = {
      playTone: vi.fn(),
      stop: vi.fn(),
    };
    const wrapper = mount(AuditoryMemoryTask, {
      props: {
        config: { startLength: 3, maxRounds: 2, toneMs: 600 },
        audioAdapter,
      },
    });

    await wrapper.find('[data-testid="audio-end-early"]').trigger("click");

    expect(wrapper.emitted("skip")).toHaveLength(1);
    expect(wrapper.emitted("complete")).toBeUndefined();
    expect(wrapper.find('[data-testid="audio-end-early"]').exists()).toBe(false);
    expect(audioAdapter.stop).toHaveBeenCalledOnce();
    wrapper.unmount();
  });
});
