import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { buildLocalDailyPlan } from "../features/today/plan";
import type { DailyPlan } from "../task-runtime/types";

export const useTrainingStore = defineStore("training", () => {
  const lightMode = ref(false);
  const plan = ref<DailyPlan>(buildLocalDailyPlan({ lightMode: lightMode.value }));
  const completedTaskSlugs = ref<string[]>([]);
  const completedSessions = ref(0);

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

  function rebuildPlan() {
    plan.value = buildLocalDailyPlan({ lightMode: lightMode.value });
    completedTaskSlugs.value = [];
  }

  function setLightMode(enabled: boolean) {
    lightMode.value = enabled;
    rebuildPlan();
  }

  function completeTask(taskSlug: string) {
    if (!completedTaskSlugs.value.includes(taskSlug)) {
      completedTaskSlugs.value.push(taskSlug);
    }
    if (completedTaskSlugs.value.length === plan.value.items.length) {
      completedSessions.value += 1;
      plan.value = { ...plan.value, status: "completed" };
    }
  }

  return {
    lightMode,
    plan,
    completedTaskSlugs,
    completedSessions,
    remainingMinutes,
    progressPercent,
    setLightMode,
    completeTask,
    rebuildPlan,
  };
});
