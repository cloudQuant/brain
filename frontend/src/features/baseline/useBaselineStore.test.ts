import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useBaselineStore } from "./useBaselineStore";

beforeEach(() => {
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
});

describe("useBaselineStore", () => {
  it("starts with null profile and no error", () => {
    const store = useBaselineStore();
    expect(store.profile).toBeNull();
    expect(store.error).toBeNull();
    expect(store.isLoading).toBe(false);
  });

  it("captures error when load fails", async () => {
    const store = useBaselineStore();
    // Mock fails because there's no real API in tests
    await store.loadProfile();
    expect(store.error).not.toBeNull();
    expect(store.profile).toBeNull();
  });
});
