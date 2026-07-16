import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { nextTick } from "vue";

import {
  PERSISTENCE_VERSION,
  loadState,
  saveState,
  todayDate,
  type PersistedState,
} from "./persistence";
import { useTrainingStore } from "./useTrainingStore";

function freshStore() {
  setActivePinia(createPinia());
  return useTrainingStore();
}

function persistedState(overrides: Partial<PersistedState> = {}): PersistedState {
  return {
    version: PERSISTENCE_VERSION,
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
    it("restores a same-day selected subset and its partial completion", async () => {
      const store = freshStore();
      store.selectPlanTasks(["visual-n-back", "stroop"]);
      store.completeTask("visual-n-back");
      await nextTick();

      const restored = freshStore();

      expect(restored.plan.items.map((item) => item.taskSlug)).toEqual([
        "visual-n-back",
        "stroop",
      ]);
      expect(restored.completedTaskSlugs).toEqual(["visual-n-back"]);
      expect(restored.plan.status).toBe("ready");
    });

    it("restores same-day completed tasks so the session resumes", () => {
      saveState(
        persistedState({
          completedTaskSlugs: ["visual-n-back", "stroop"],
          completedSessions: 0,
        }),
      );
      const store = freshStore();

      expect(store.completedTaskSlugs).toEqual(["visual-n-back", "stroop"]);
      // With 13 tasks total, 2 completed = ~15%
      expect(store.progressPercent).toBe(Math.round((2 / store.plan.items.length) * 100));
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

    it("trims an oversized persisted score history to 1000 records during hydration", () => {
      const taskScoreHistory = Array.from({ length: 1001 }, (_, index) => ({
        id: `persisted-score-${index}`,
        taskSlug: "stroop",
        completedAt: "2026-07-12T08:00:00.000Z",
        correctCount: 1,
        totalCount: 1,
        accuracy: 1,
        medianReactionMs: null,
      }));
      saveState(persistedState({ taskScoreHistory }));

      const store = freshStore();

      expect(store.taskScoreHistory).toHaveLength(1000);
      expect(store.taskScoreHistory[0]?.id).toBe("persisted-score-0");
      expect(store.taskScoreHistory[999]?.id).toBe("persisted-score-999");
      expect(store.taskScoreHistory.some((record) => record.id === "persisted-score-1000")).toBe(false);
    });
  });

  describe("completeTask (immutability + idempotency)", () => {
    it("selects a valid distinct subset and completes after only those tasks", () => {
      const store = freshStore();

      store.selectPlanTasks(["visual-search", "stroop"]);

      expect(store.plan.items.map((item) => item.taskSlug)).toEqual(["stroop", "visual-search"]);
      expect(store.plan.estimatedMinutes).toBe(
        store.plan.items.reduce((total, item) => total + item.estimatedMinutes, 0),
      );

      store.completeTask("stroop");
      expect(store.plan.status).toBe("ready");
      store.completeTask("visual-search");
      store.completeTask("visual-search");

      expect(store.plan.status).toBe("completed");
      expect(store.completedSessions).toBe(1);
    });

    it("rejects empty, unknown, and duplicate plan selections without changing the plan", () => {
      const store = freshStore();
      const before = store.plan;

      expect(() => store.selectPlanTasks([])).toThrow();
      expect(() => store.selectPlanTasks(["missing-task"])).toThrow();
      expect(() => store.selectPlanTasks(["stroop", "stroop"])).toThrow();
      expect(store.plan).toBe(before);
    });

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
    it("records a task score and retains it in local history", async () => {
      const store = freshStore();
      const recordTaskScore = (store as unknown as {
        recordTaskScore: (score: {
          taskSlug: string;
          completedAt: string;
          correctCount: number;
          totalCount: number;
          accuracy: number | null;
          medianReactionMs: number | null;
        }) => void;
      }).recordTaskScore;

      expect(recordTaskScore).toEqual(expect.any(Function));
      recordTaskScore({
        taskSlug: "visual-n-back",
        completedAt: "2026-07-12T08:00:00.000Z",
        correctCount: 8,
        totalCount: 12,
        accuracy: 0.6667,
        medianReactionMs: 740,
      });
      await nextTick();

      expect(store.taskScoreHistory).toEqual([
        expect.objectContaining({
          taskSlug: "visual-n-back",
          correctCount: 8,
          totalCount: 12,
          accuracy: 0.6667,
          medianReactionMs: 740,
        }),
      ]);
      expect(loadState()?.taskScoreHistory).toEqual([
        expect.objectContaining({ taskSlug: "visual-n-back" }),
      ]);
    });

    it("retains at least 1000 score records for the monthly calendar", () => {
      const store = freshStore();

      for (let index = 0; index < 1001; index += 1) {
        store.recordTaskScore({
          taskSlug: "stroop",
          completedAt: `2026-07-${String((index % 28) + 1).padStart(2, "0")}T08:00:00.000Z`,
          correctCount: 1,
          totalCount: 1,
          accuracy: 1,
          medianReactionMs: null,
        });
      }

      expect(store.taskScoreHistory).toHaveLength(1000);
    });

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
