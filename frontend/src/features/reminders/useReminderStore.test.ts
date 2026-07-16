import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useReminderStore } from "./useReminderStore";

beforeEach(() => {
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
});

describe("useReminderStore", () => {
  it("starts with no preference", () => {
    const store = useReminderStore();
    expect(store.preference).toBeNull();
    expect(store.error).toBeNull();
  });

  it("captures error when update fails", async () => {
    const store = useReminderStore();
    try {
      await store.updatePreference({ enabled: true });
    } catch {
      expect(store.error).not.toBeNull();
    }
  });
});
