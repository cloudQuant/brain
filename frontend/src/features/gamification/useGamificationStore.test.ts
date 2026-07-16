import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useGamificationStore } from "./useGamificationStore";

beforeEach(() => {
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
});

describe("useGamificationStore", () => {
  it("starts with empty streak and achievements", () => {
    const store = useGamificationStore();
    expect(store.streak).toBeNull();
    expect(store.achievements).toEqual([]);
  });

  it("captures error when load fails", async () => {
    const store = useGamificationStore();
    await store.loadAll();
    expect(store.error).not.toBeNull();
  });
});
