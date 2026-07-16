import { afterEach, beforeEach, describe, expect, it } from "vitest";

import {
  PERSISTENCE_VERSION,
  clearState,
  isPersistedState,
  loadState,
  saveState,
  todayDate,
} from "./persistence";
import type { PersistedState } from "./persistence";

function sampleState(overrides: Partial<PersistedState> = {}): PersistedState {
  return {
    version: PERSISTENCE_VERSION,
    planDate: todayDate(),
    lightMode: false,
    reducedMotion: true,
    soundEnabled: false,
    completedTaskSlugs: ["stroop"],
    completedSessions: 1,
    planStatus: "ready",
    ...overrides,
  };
}

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  localStorage.clear();
});

describe("persistence", () => {
  it("round-trips a valid state through save and load", () => {
    saveState(sampleState());
    expect(loadState()).toEqual(sampleState());
  });

  it("returns null when nothing is stored", () => {
    expect(loadState()).toBeNull();
  });

  it("returns null for malformed JSON", () => {
    localStorage.setItem(`braindaily:state:v${PERSISTENCE_VERSION}`, "{not json");
    expect(loadState()).toBeNull();
  });

  it("rejects state with the wrong version", () => {
    saveState(sampleState({ version: 999 }));
    expect(loadState()).toBeNull();
  });

  it("rejects state with non-string completed task slugs", () => {
    const bad = sampleState();
    (bad.completedTaskSlugs as unknown[]).push(42);
    localStorage.setItem(`braindaily:state:v${PERSISTENCE_VERSION}`, JSON.stringify(bad));
    expect(loadState()).toBeNull();
  });

  it("clearState removes persisted data", () => {
    saveState(sampleState());
    clearState();
    expect(loadState()).toBeNull();
  });

  it("ignores v1 records from before the playable task rollout", () => {
    const legacyState = { ...sampleState(), version: 1 };
    localStorage.setItem("braindaily:state:v1", JSON.stringify(legacyState));

    expect(loadState()).toBeNull();
  });

  it("todayDate returns the local calendar day as YYYY-MM-DD (FR-6 boundary)", () => {
    const now = new Date();
    const expected = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(
      now.getDate(),
    ).padStart(2, "0")}`;
    expect(todayDate()).toBe(expected);
    expect(todayDate()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  describe("isPersistedState", () => {
    it("validates a well-formed state", () => {
      expect(isPersistedState(sampleState())).toBe(true);
    });

    it("rejects an invalid plan status", () => {
      expect(isPersistedState(sampleState({ planStatus: "bogus" as never }))).toBe(false);
    });

    it("rejects null and primitives", () => {
      expect(isPersistedState(null)).toBe(false);
      expect(isPersistedState("hello")).toBe(false);
      expect(isPersistedState(42)).toBe(false);
    });

    it("rejects NaN, Infinity, or negative completedSessions", () => {
      expect(isPersistedState(sampleState({ completedSessions: NaN }))).toBe(false);
      expect(isPersistedState(sampleState({ completedSessions: Infinity }))).toBe(false);
      expect(isPersistedState(sampleState({ completedSessions: -1 }))).toBe(false);
    });

    it("validates an optional non-empty, known, distinct selected-task subset", () => {
      expect(
        isPersistedState({
          ...sampleState(),
          selectedTaskSlugs: ["visual-n-back", "stroop"],
        }),
      ).toBe(true);
      expect(isPersistedState({ ...sampleState(), selectedTaskSlugs: [] })).toBe(false);
      expect(
        isPersistedState({ ...sampleState(), selectedTaskSlugs: ["stroop", "stroop"] }),
      ).toBe(false);
      expect(
        isPersistedState({ ...sampleState(), selectedTaskSlugs: ["unknown-task"] }),
      ).toBe(false);
    });

    it("accepts legacy v2 state without selectedTaskSlugs", () => {
      const legacyV2 = sampleState();

      expect(isPersistedState(legacyV2)).toBe(true);
    });
  });
});
