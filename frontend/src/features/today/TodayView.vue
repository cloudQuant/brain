<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { domainLabels } from "../../shared/domainLabels";
import { useApiSession } from "../../shared/useApiSession";
import { useAuthStore } from "../../shared/useAuthStore";
import { useTrainingStore } from "../../shared/useTrainingStore";
import { taskRegistry } from "../../task-runtime/registry";
import type { DifficultyLevel } from "../../task-runtime/types";

const emit = defineEmits<{ start: [taskSlug?: string] }>();
const auth = useAuthStore();
const store = useTrainingStore();
const apiSession = useApiSession();

const useApi = computed(() => auth.isAuthenticated);

const planItems = computed(() =>
  useApi.value
    ? apiSession.plan.value?.items ?? []
    : store.plan.items.map((item) => ({
      task_slug: item.taskSlug,
      estimated_minutes: item.estimatedMinutes,
      domain: item.domain,
    })),
);
const selectedTaskSlugs = ref<string[]>([]);
const plannedTaskSlugs = computed(() => planItems.value.map((item) => item.task_slug));
const planCompleted = computed(() =>
  useApi.value
    ? apiSession.plan.value?.status === "completed"
    : store.plan.status === "completed",
);
const selectionLocked = computed(() =>
  useApi.value
    ? apiSession.resumable.value
      || apiSession.completedTaskSlugs.value.length > 0
      || planCompleted.value
    : store.completedTaskSlugs.length > 0 || store.plan.status !== "ready",
);
const selectedMinutes = computed(() =>
  taskRegistry.reduce((total, task) => {
    if (!selectedTaskSlugs.value.includes(task.slug)) {
      return total;
    }
    const planItem = planItems.value.find((item) => item.task_slug === task.slug);
    if (useApi.value && planItem) {
      return total + planItem.estimated_minutes;
    }
    const lightMode = useApi.value
      ? auth.user?.preferences.light_mode === true
      : store.lightMode;
    return total + (lightMode ? Math.min(task.defaultMinutes, 2) : task.defaultMinutes);
  }, 0),
);
const progressPercent = computed(() =>
  useApi.value ? apiSession.progressPercent.value : store.progressPercent,
);
const statusText = computed(() => {
  if (useApi.value) {
    return apiSession.plan.value?.status === "completed"
      ? "今天已完成"
      : `已完成 ${apiSession.completedTaskSlugs.value.length}/${planItems.value.length}`;
  }
  return store.plan.status === "completed" ? "今天已完成" : `剩余 ${store.remainingMinutes} 分钟`;
});
const lockedProgress = computed(() => {
  if (useApi.value) {
    return apiSession.resumable.value
      ? apiSession.resumableProgress.value
      : { completed: apiSession.completedTaskSlugs.value.length, total: planItems.value.length };
  }
  return { completed: store.completedTaskSlugs.length, total: store.plan.items.length };
});

watch(
  plannedTaskSlugs,
  (slugs) => {
    if (!selectionLocked.value) {
      selectedTaskSlugs.value = [...slugs];
    }
  },
  { immediate: true },
);

function toggleTask(slug: string, checked: boolean) {
  selectedTaskSlugs.value = checked
    ? [...selectedTaskSlugs.value, slug]
    : selectedTaskSlugs.value.filter((selected) => selected !== slug);
}

async function startSelectedTasks() {
  if (planCompleted.value) {
    return;
  }
  if (selectionLocked.value) {
    emit("start");
    return;
  }
  if (selectedTaskSlugs.value.length === 0) {
    return;
  }
  if (useApi.value) {
    await apiSession.updatePlanSelection(selectedTaskSlugs.value);
  } else {
    store.selectPlanTasks(selectedTaskSlugs.value);
  }
  emit("start");
}

async function startOnlyTask(slug: string) {
  if (planCompleted.value) {
    return;
  }
  if (selectionLocked.value) {
    emit("start");
    return;
  }
  if (useApi.value) {
    await apiSession.updatePlanSelection([slug]);
  } else {
    store.selectPlanTasks([slug]);
  }
  emit("start");
}

watch(
  () => auth.isAuthenticated,
  (authenticated) => {
    if (authenticated) {
      void apiSession.loadPlan();
    }
  },
  { immediate: true },
);
</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">每日 10-15 分钟</p>
        <h1>今日训练</h1>
      </div>
      <button
        class="primary-action"
        data-testid="start-training"
        type="button"
        :disabled="planCompleted || (!selectionLocked && selectedTaskSlugs.length === 0)"
        @click="startSelectedTasks"
      >
        <template v-if="planCompleted">今天已完成</template>
        <template v-else-if="selectionLocked">
          继续训练（已完成 {{ lockedProgress.completed }}/{{ lockedProgress.total }}）
        </template>
        <template v-else>开始训练</template>
      </button>
    </header>

    <section class="summary-band" data-testid="today-summary" aria-label="今日概览">
      <div>
        <span class="metric-value">{{ selectedMinutes }}</span>
        <span class="metric-label">分钟计划</span>
      </div>
      <div>
        <span class="metric-value">{{ progressPercent }}%</span>
        <span class="metric-label">{{ statusText }}</span>
      </div>
      <div>
        <span class="metric-value">{{ selectedTaskSlugs.length }}</span>
        <span class="metric-label">训练任务</span>
      </div>
    </section>

    <!-- Difficulty selector -->
    <section
      v-if="!useApi"
      class="difficulty-selector"
      data-testid="difficulty-selector"
      aria-label="难度选择"
    >
      <label for="difficulty-select">难度：</label>
      <select id="difficulty-select" :value="String(store.difficultyLevel)" @change="store.setDifficultyLevel(Number(($event.target as HTMLSelectElement).value) as DifficultyLevel)">
        <option value="1">小学</option>
        <option value="2">中学</option>
        <option value="3">高中</option>
        <option value="4">大学</option>
        <option value="5">研究生</option>
      </select>
      <span class="current-difficulty">{{ store.difficultyLabel }}</span>
    </section>

    <section class="task-grid" aria-label="可选训练任务">
      <article v-for="task in taskRegistry" :key="task.slug" class="task-card" data-testid="task-card">
        <div class="task-card-header">
          <span class="domain-chip">{{ domainLabels[task.domain] }}</span>
          <span class="task-minutes">{{ task.defaultMinutes }} 分钟</span>
        </div>
        <h2>{{ task.name }}</h2>
        <p>{{ task.description }}</p>
        <div class="task-card-header">
          <span v-if="plannedTaskSlugs.includes(task.slug)" class="badge-preview">今日推荐</span>
          <span v-if="task.status === 'experimental'" class="badge-preview">实验</span>
        </div>
        <div class="task-card-actions">
          <label>
            <input
              :checked="selectedTaskSlugs.includes(task.slug)"
              :disabled="selectionLocked"
              :data-testid="'task-selector'"
              type="checkbox"
              @change="toggleTask(task.slug, ($event.target as HTMLInputElement).checked)"
            >
            选择此项
          </label>
          <button
            class="secondary-action"
            :data-testid="`start-task-${task.slug}`"
            type="button"
            :disabled="selectionLocked"
            @click="startOnlyTask(task.slug)"
          >
            训练此项
          </button>
        </div>
      </article>
    </section>

    <p class="disclaimer">仅用于个人趋势跟踪，不用于诊断、治疗或疾病风险判断。</p>
  </section>
</template>
