import { afterEach, describe, expect, it, vi } from "vitest";

import {
  buildAuditorySequence,
  createWebAudioToneAdapter,
} from "./auditory-memory";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("auditory-memory audio support", () => {
  it("builds a deterministic note sequence from an injected random source", () => {
    const values = [0, 0.15, 0.3, 0.45];
    let index = 0;

    expect(buildAuditorySequence(4, () => values[index++]!)).toEqual([
      "do",
      "re",
      "mi",
      "fa",
    ]);
  });

  it("plays a pitched Web Audio oscillator and releases it on stop", () => {
    const oscillator = {
      frequency: { setValueAtTime: vi.fn() },
      connect: vi.fn(),
      disconnect: vi.fn(),
      start: vi.fn(),
      stop: vi.fn(),
      onended: null as (() => void) | null,
    };
    const gain = {
      gain: {
        setValueAtTime: vi.fn(),
        exponentialRampToValueAtTime: vi.fn(),
      },
      connect: vi.fn(),
      disconnect: vi.fn(),
    };
    const close = vi.fn().mockResolvedValue(undefined);

    class FakeAudioContext {
      currentTime = 1;
      state = "running";
      destination = {};
      createOscillator = vi.fn(() => oscillator);
      createGain = vi.fn(() => gain);
      resume = vi.fn().mockResolvedValue(undefined);
      close = close;
    }

    vi.stubGlobal("AudioContext", FakeAudioContext);

    const adapter = createWebAudioToneAdapter();
    adapter.playTone("mi", 240);

    expect(oscillator.frequency.setValueAtTime).toHaveBeenCalledWith(329.63, 1);
    expect(oscillator.start).toHaveBeenCalledWith(1);
    expect(oscillator.stop).toHaveBeenCalledWith(1.24);

    adapter.stop();
    expect(oscillator.disconnect).toHaveBeenCalledOnce();
    expect(gain.disconnect).toHaveBeenCalledOnce();
    expect(close).toHaveBeenCalledOnce();
  });
});
