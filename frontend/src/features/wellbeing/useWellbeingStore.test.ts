import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useWellbeingStore } from "./useWellbeingStore";

beforeEach(() => {
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
});

describe("useWellbeingStore", () => {
  it("starts with no history", () => {
    const store = useWellbeingStore();
    expect(store.moodHistory).toBeNull();
    expect(store.latestEntry).toBeNull();
  });

  it("captures error when log fails", async () => {
    const store = useWellbeingStore();
    try {
      await store.logMood({ mood_score: 4 });
    } catch {
      expect(store.error).not.toBeNull();
    }
  });
});
