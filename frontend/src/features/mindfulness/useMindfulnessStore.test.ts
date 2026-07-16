import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useMindfulnessStore } from "./useMindfulnessStore";

beforeEach(() => {
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
});

describe("useMindfulnessStore", () => {
  it("starts in idle phase", () => {
    const store = useMindfulnessStore();
    expect(store.phase).toBe("idle");
    expect(store.breathCycle).toBe(0);
    expect(store.totalBreaths).toBe(0);
    expect(store.focusScore).toBe(0);
  });

  it("transitions to breathing phase", () => {
    const store = useMindfulnessStore();
    store.startBreathingSession();
    expect(store.phase).toBe("breathing");
  });

  it("increments breath cycles", () => {
    const store = useMindfulnessStore();
    store.startBreathingSession();
    store.incrementBreathCycle();
    store.incrementBreathCycle();
    expect(store.breathCycle).toBe(2);
    expect(store.totalBreaths).toBe(2);
  });

  it("tracks focus events", () => {
    const store = useMindfulnessStore();
    store.startBreathingSession();
    store.recordFocusEvent(true);
    store.recordFocusEvent(true);
    store.recordFocusEvent(false);
    expect(store.focusScore).toBe(1);
  });

  it("completes session", () => {
    const store = useMindfulnessStore();
    store.startBreathingSession();
    store.completeSession();
    expect(store.phase).toBe("complete");
  });

  it("resets to idle", () => {
    const store = useMindfulnessStore();
    store.startBreathingSession();
    store.incrementBreathCycle();
    store.reset();
    expect(store.phase).toBe("idle");
    expect(store.breathCycle).toBe(0);
    expect(store.focusScore).toBe(0);
  });
});
