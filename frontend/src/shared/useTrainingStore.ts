import { defineStore } from "pinia";
import { computed, ref, watch } from "vue";

import { buildLocalDailyPlan } from "../features/today/plan";
import { DIFFICULTY_LABELS } from "../task-runtime/types";
import type { DailyPlan, DifficultyLevel, TaskScoreRecord } from "../task-runtime/types";
import {
  PERSISTENCE_VERSION,
  loadState,
  saveState,
  todayDate,
  type PersistedState,
} from "./persistence";

/**
 * Training store with local persistence (FR-1 guest data, FR-6 same-day resume).
 *
 * State immutability: collections are replaced, never mutated in place, so
 * reactivity and the persistence watcher fire on every change.
 */
export const useTrainingStore = defineStore("training", () => {
  const MAX_TASK_SCORE_HISTORY = 1000;
  const persisted = loadState();
  const sameDay = persisted?.planDate === todayDate();

  const lightMode = ref(persisted?.lightMode ?? false);
  const reducedMotion = ref(persisted?.reducedMotion ?? false);
  const soundEnabled = ref(persisted?.soundEnabled ?? true);
  const difficultyLevel = ref(((persisted?.difficultyLevel ?? 2) as DifficultyLevel));
  const selectedPlanTaskSlugs = ref<string[] | undefined>(
    sameDay ? persisted?.selectedTaskSlugs : undefined,
  );
  const plan = ref<DailyPlan>(
    buildLocalDailyPlan({
      lightMode: lightMode.value,
      difficultyLevel: difficultyLevel.value,
      selectedTaskSlugs: selectedPlanTaskSlugs.value,
    }),
  );
  // Filter restored slugs against the current plan so a renamed/removed task
  // cannot inflate progress or block plan completion (stale-slug guard).
  const restoredSlugs = sameDay
    ? (persisted?.completedTaskSlugs ?? []).filter((slug) =>
      plan.value.items.some((item) => item.taskSlug === slug),
    )
    : [];
  // Only task-level completion is persisted (FR-6). Trial-level resume
  // (mid-task) is deferred; a reload restarts the current task from trial 1.
  const completedTaskSlugs = ref<string[]>(restoredSlugs);
  const completedSessions = ref(sameDay ? persisted?.completedSessions ?? 0 : 0);
  // Unlike the daily plan, score history intentionally spans calendar days.
  const taskScoreHistory = ref<TaskScoreRecord[]>(
    (persisted?.taskScoreHistory ?? []).slice(0, MAX_TASK_SCORE_HISTORY),
  );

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
      version: PERSISTENCE_VERSION,
      planDate: todayDate(),
      lightMode: lightMode.value,
      reducedMotion: reducedMotion.value,
      soundEnabled: soundEnabled.value,
      difficultyLevel: difficultyLevel.value,
      completedTaskSlugs: completedTaskSlugs.value,
      completedSessions: completedSessions.value,
      planStatus: plan.value.status,
      selectedTaskSlugs: selectedPlanTaskSlugs.value,
      taskScoreHistory: taskScoreHistory.value,
    };
    saveState(state);
  }

  watch(
    [lightMode, reducedMotion, soundEnabled, difficultyLevel, selectedPlanTaskSlugs, completedTaskSlugs, completedSessions, taskScoreHistory, plan],
    persist,
  );

  function rebuildPlan() {
    selectedPlanTaskSlugs.value = undefined;
    plan.value = buildLocalDailyPlan({ lightMode: lightMode.value, difficultyLevel: difficultyLevel.value });
    completedTaskSlugs.value = [];
  }

  function setLightMode(enabled: boolean) {
    lightMode.value = enabled;
    rebuildPlan();
  }

  function selectPlanTasks(selectedTaskSlugs: string[]) {
    const nextPlan = buildLocalDailyPlan({
      lightMode: lightMode.value,
      difficultyLevel: difficultyLevel.value,
      selectedTaskSlugs,
    });
    selectedPlanTaskSlugs.value = nextPlan.items.map((item) => item.taskSlug);
    plan.value = nextPlan;
    completedTaskSlugs.value = [];
  }

  function setDifficultyLevel(level: DifficultyLevel) {
    difficultyLevel.value = level;
    rebuildPlan();
  }

  const difficultyLabel = computed(() => DIFFICULTY_LABELS[difficultyLevel.value]);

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

  function recordTaskScore(score: Omit<TaskScoreRecord, "id">) {
    const record: TaskScoreRecord = {
      ...score,
      id: `local-score-${score.completedAt}-${score.taskSlug}-${taskScoreHistory.value.length}`,
    };
    taskScoreHistory.value = [record, ...taskScoreHistory.value].slice(0, MAX_TASK_SCORE_HISTORY);
  }

  function resetAll() {
    lightMode.value = false;
    reducedMotion.value = false;
    soundEnabled.value = true;
    difficultyLevel.value = 2;
    selectedPlanTaskSlugs.value = undefined;
    plan.value = buildLocalDailyPlan({ lightMode: false, difficultyLevel: 2 });
    completedTaskSlugs.value = [];
    completedSessions.value = 0;
    taskScoreHistory.value = [];
  }

  return {
    lightMode,
    reducedMotion,
    soundEnabled,
    difficultyLevel,
    difficultyLabel,
    plan,
    completedTaskSlugs,
    completedSessions,
    taskScoreHistory,
    remainingMinutes,
    progressPercent,
    setLightMode,
    selectPlanTasks,
    setReducedMotion,
    setSoundEnabled,
    setDifficultyLevel,
    completeTask,
    recordTaskScore,
    rebuildPlan,
    resetAll,
  };
});
