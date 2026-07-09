import { defineStore } from "pinia";
import { computed, ref, watch } from "vue";

import { buildLocalDailyPlan } from "../features/today/plan";
import type { DailyPlan } from "../task-runtime/types";
import { loadState, saveState, todayDate, type PersistedState } from "./persistence";

/**
 * Training store with local persistence (FR-1 guest data, FR-6 same-day resume).
 *
 * State immutability: collections are replaced, never mutated in place, so
 * reactivity and the persistence watcher fire on every change.
 */
export const useTrainingStore = defineStore("training", () => {
  const persisted = loadState();
  const sameDay = persisted?.planDate === todayDate();

  const lightMode = ref(persisted?.lightMode ?? false);
  const reducedMotion = ref(persisted?.reducedMotion ?? false);
  const soundEnabled = ref(persisted?.soundEnabled ?? true);
  const plan = ref<DailyPlan>(buildLocalDailyPlan({ lightMode: lightMode.value }));
  // Filter restored slugs against the current plan so a renamed/removed task
  // cannot inflate progress or block plan completion (stale-slug guard).
  const validSlugs = new Set(plan.value.items.map((item) => item.taskSlug));
  const restoredSlugs = sameDay
    ? (persisted?.completedTaskSlugs ?? []).filter((slug) => validSlugs.has(slug))
    : [];
  // Only task-level completion is persisted (FR-6). Trial-level resume
  // (mid-task) is deferred; a reload restarts the current task from trial 1.
  const completedTaskSlugs = ref<string[]>(restoredSlugs);
  const completedSessions = ref(sameDay ? persisted?.completedSessions ?? 0 : 0);

  if (
    sameDay &&
    persisted?.planStatus === "completed" &&
    completedTaskSlugs.value.length === plan.value.items.length
  ) {
    plan.value = { ...plan.value, status: "completed" };
  }

  const remainingMinutes = computed(() => {
    const completed = new Set(completedTaskSlugs.value);
    return plan.value.items
      .filter((item) => !completed.has(item.taskSlug))
      .reduce((total, item) => total + item.estimatedMinutes, 0);
  });

  const progressPercent = computed(() => {
    if (plan.value.items.length === 0) {
      return 0;
    }
    return Math.round((completedTaskSlugs.value.length / plan.value.items.length) * 100);
  });

  function persist() {
    const state: PersistedState = {
      version: 1,
      planDate: todayDate(),
      lightMode: lightMode.value,
      reducedMotion: reducedMotion.value,
      soundEnabled: soundEnabled.value,
      completedTaskSlugs: completedTaskSlugs.value,
      completedSessions: completedSessions.value,
      planStatus: plan.value.status,
    };
    saveState(state);
  }

  watch(
    [lightMode, reducedMotion, soundEnabled, completedTaskSlugs, completedSessions, plan],
    persist,
  );

  function rebuildPlan() {
    plan.value = buildLocalDailyPlan({ lightMode: lightMode.value });
    completedTaskSlugs.value = [];
  }

  function setLightMode(enabled: boolean) {
    lightMode.value = enabled;
    rebuildPlan();
  }

  function setReducedMotion(enabled: boolean) {
    reducedMotion.value = enabled;
  }

  function setSoundEnabled(enabled: boolean) {
    soundEnabled.value = enabled;
  }

  function completeTask(taskSlug: string) {
    if (completedTaskSlugs.value.includes(taskSlug)) {
      return;
    }
    completedTaskSlugs.value = [...completedTaskSlugs.value, taskSlug];
    if (completedTaskSlugs.value.length === plan.value.items.length) {
      completedSessions.value += 1;
      plan.value = { ...plan.value, status: "completed" };
    }
  }

  function resetAll() {
    lightMode.value = false;
    reducedMotion.value = false;
    soundEnabled.value = true;
    plan.value = buildLocalDailyPlan({ lightMode: false });
    completedTaskSlugs.value = [];
    completedSessions.value = 0;
  }

  return {
    lightMode,
    reducedMotion,
    soundEnabled,
    plan,
    completedTaskSlugs,
    completedSessions,
    remainingMinutes,
    progressPercent,
    setLightMode,
    setReducedMotion,
    setSoundEnabled,
    completeTask,
    rebuildPlan,
    resetAll,
  };
});
