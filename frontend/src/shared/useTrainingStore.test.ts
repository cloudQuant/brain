import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { nextTick } from "vue";

import { loadState, saveState, todayDate, type PersistedState } from "./persistence";
import { useTrainingStore } from "./useTrainingStore";

function freshStore() {
  setActivePinia(createPinia());
  return useTrainingStore();
}

function persistedState(overrides: Partial<PersistedState> = {}): PersistedState {
  return {
    version: 1,
    planDate: todayDate(),
    lightMode: false,
    reducedMotion: false,
    soundEnabled: true,
    completedTaskSlugs: [],
    completedSessions: 0,
    planStatus: "ready",
    ...overrides,
  };
}

beforeEach(() => {
  localStorage.clear();
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
});

describe("useTrainingStore", () => {
  describe("hydration (FR-1 / FR-6)", () => {
    it("restores same-day completed tasks so the session resumes", () => {
      saveState(
        persistedState({
          completedTaskSlugs: ["visual-n-back", "stroop"],
          completedSessions: 0,
        }),
      );
      const store = freshStore();

      expect(store.completedTaskSlugs).toEqual(["visual-n-back", "stroop"]);
      expect(store.progressPercent).toBe(40);
    });

    it("restores completed session count from the same day", () => {
      saveState(persistedState({ completedSessions: 3 }));
      expect(freshStore().completedSessions).toBe(3);
    });

    it("resets completed tasks when the stored plan is from a different day", () => {
      saveState(
        persistedState({
          planDate: "2000-01-01",
          completedTaskSlugs: ["stroop"],
          completedSessions: 5,
        }),
      );
      const store = freshStore();

      expect(store.completedTaskSlugs).toEqual([]);
      expect(store.completedSessions).toBe(0);
    });

    it("restores preference toggles", () => {
      saveState(persistedState({ reducedMotion: true, soundEnabled: false, lightMode: true }));
      const store = freshStore();

      expect(store.reducedMotion).toBe(true);
      expect(store.soundEnabled).toBe(false);
      expect(store.lightMode).toBe(true);
    });

    it("marks the plan completed when a finished same-day state is restored", () => {
      const store = freshStore();
      const allSlugs = store.plan.items.map((item) => item.taskSlug);
      saveState(
        persistedState({
          completedTaskSlugs: allSlugs,
          completedSessions: 1,
          planStatus: "completed",
        }),
      );
      const restored = freshStore();
      expect(restored.plan.status).toBe("completed");
    });
  });

  describe("completeTask (immutability + idempotency)", () => {
    it("appends a completed slug immutably without mutating the array reference", async () => {
      const store = freshStore();
      const before = store.completedTaskSlugs;
      store.completeTask("stroop");
      await nextTick();

      expect(store.completedTaskSlugs).toEqual(["stroop"]);
      expect(store.completedTaskSlugs).not.toBe(before);
    });

    it("does not duplicate an already-completed slug", async () => {
      const store = freshStore();
      store.completeTask("stroop");
      store.completeTask("stroop");
      await nextTick();

      expect(store.completedTaskSlugs).toEqual(["stroop"]);
    });

    it("increments completedSessions and marks the plan completed only when all tasks done", () => {
      const store = freshStore();
      const slugs = store.plan.items.map((item) => item.taskSlug);
      slugs.slice(0, -1).forEach((slug) => store.completeTask(slug));

      expect(store.completedSessions).toBe(0);
      expect(store.plan.status).toBe("ready");

      store.completeTask(slugs[slugs.length - 1]!);
      expect(store.completedSessions).toBe(1);
      expect(store.plan.status).toBe("completed");
    });
  });

  describe("preferences", () => {
    it("setLightMode rebuilds a shorter plan and clears completed tasks", () => {
      const store = freshStore();
      const normalMinutes = store.plan.estimatedMinutes;
      store.completeTask("stroop");
      store.setLightMode(true);

      expect(store.lightMode).toBe(true);
      expect(store.plan.estimatedMinutes).toBeLessThan(normalMinutes);
      expect(store.completedTaskSlugs).toEqual([]);
    });

    it("setReducedMotion and setSoundEnabled update their flags", () => {
      const store = freshStore();
      store.setReducedMotion(true);
      store.setSoundEnabled(false);

      expect(store.reducedMotion).toBe(true);
      expect(store.soundEnabled).toBe(false);
    });
  });

  describe("persistence on change", () => {
    it("writes completed tasks to localStorage", async () => {
      const store = freshStore();
      store.completeTask("stroop");
      await nextTick();

      const persisted = loadState();
      expect(persisted?.completedTaskSlugs).toEqual(["stroop"]);
    });

    it("resetAll clears persisted state", async () => {
      const store = freshStore();
      store.completeTask("stroop");
      await nextTick();
      store.resetAll();
      await nextTick();

      expect(loadState()?.completedTaskSlugs).toEqual([]);
      expect(store.completedSessions).toBe(0);
    });
  });
});
