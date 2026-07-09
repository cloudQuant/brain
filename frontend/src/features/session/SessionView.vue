<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { domainLabels } from "../../shared/domainLabels";
import { useApiSession } from "../../shared/useApiSession";
import { useAuthStore } from "../../shared/useAuthStore";
import { useTrainingStore } from "../../shared/useTrainingStore";
import { scoreTrials } from "../../task-runtime/scoring";
import { getTaskComponent, isTaskImplemented } from "../../task-runtime/task-components";
import { taskBySlug } from "../../task-runtime/registry";
import type { DailyPlanItem, TrialRecord } from "../../task-runtime/types";

interface CurrentItem {
  id: string;
  taskSlug: string;
  taskVersion: string;
  domain: string;
  estimatedMinutes: number;
  config: Record<string, unknown>;
}

const auth = useAuthStore();
const store = useTrainingStore();
const apiSession = useApiSession();
const currentTaskTrials = ref<TrialRecord[]>([]);
const error = ref<string | null>(null);

const useApi = computed(() => auth.isAuthenticated);

const currentItem = computed<CurrentItem | null>(() => {
  if (useApi.value) {
    const item = apiSession.currentItem.value;
    if (!item) {
      return null;
    }
    return {
      id: item.id,
      taskSlug: item.task_slug,
      taskVersion: item.task_version,
      domain: item.domain,
      estimatedMinutes: item.estimated_minutes,
      config: camelConfig(item.config),
    };
  }
  const local = store.plan.items.find((item) => !store.completedTaskSlugs.includes(item.taskSlug));
  return local ? toCurrentItem(local) : null;
});

function toCurrentItem(item: DailyPlanItem): CurrentItem {
  return {
    id: item.id,
    taskSlug: item.taskSlug,
    taskVersion: item.taskVersion,
    domain: item.domain,
    estimatedMinutes: item.estimatedMinutes,
    config: item.config,
  };
}

/** Backend configs are snake_case (grid_size); task components expect camelCase. */
function camelConfig(config: Record<string, unknown>): Record<string, unknown> {
  const result: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(config)) {
    const camel = key.replace(/_([a-z])/g, (_, c: string) => c.toUpperCase());
    result[camel] = value;
  }
  return result;
}

const currentTask = computed(() => (currentItem.value ? taskBySlug(currentItem.value.taskSlug) : undefined));
const currentComponent = computed(() => (currentItem.value ? getTaskComponent(currentItem.value.taskSlug) : null));
const currentScore = computed(() => scoreTrials(currentTaskTrials.value));
const progressPercent = computed(() => (useApi.value ? apiSession.progressPercent.value : store.progressPercent));
const isComplete = computed(() =>
  useApi.value ? apiSession.isComplete.value : store.plan.status === "completed",
);

function onTrial(trial: TrialRecord) {
  currentTaskTrials.value = [...currentTaskTrials.value, trial];
  if (useApi.value) {
    apiSession.bufferTrial({
      trial_index: trial.trialIndex,
      stimulus: trial.stimulus,
      response: trial.response,
      correct: trial.correct,
      reaction_ms: trial.reactionMs,
    });
  }
}

async function onTaskComplete() {
  const item = currentItem.value;
  if (!item) {
    return;
  }
  try {
    if (useApi.value) {
      await apiSession.completeTask(item.taskSlug);
    } else {
      store.completeTask(item.taskSlug);
    }
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : "提交失败，请重试。";
  }
  currentTaskTrials.value = [];
}

async function ensureApiReady() {
  if (!useApi.value) {
    return;
  }
  try {
    if (!apiSession.plan.value) {
      await apiSession.loadPlan();
    }
    // Session creation is handled by startTask on the first task; calling it
    // here too would race the watcher and create two sessions.
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : "无法加载训练计划。";
  }
}

watch(
  () => auth.isAuthenticated,
  (authenticated) => {
    if (authenticated) {
      void ensureApiReady();
    }
  },
  { immediate: true },
);

watch(currentItem, async (item) => {
  if (useApi.value && item) {
    currentTaskTrials.value = [];
    try {
      await apiSession.startTask(item.taskSlug, item.taskVersion);
    } catch (exc) {
      error.value = exc instanceof Error ? exc.message : "无法开始任务。";
    }
  }
});

watch(isComplete, async (complete) => {
  if (complete && useApi.value) {
    try {
      await apiSession.completeSession();
    } catch (exc) {
      error.value = exc instanceof Error ? exc.message : "无法完成训练。";
    }
  }
});
</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">{{ useApi ? "云端训练" : "Session Shell" }}</p>
        <h1>训练</h1>
      </div>
      <span class="progress-pill" data-testid="session-progress">{{ progressPercent }}%</span>
    </header>

    <p v-if="error" class="schulte-feedback" data-testid="session-error" aria-live="polite">
      {{ error }}
    </p>

    <section
      v-if="currentItem && currentTask && currentComponent"
      class="training-panel"
      data-testid="training-panel"
    >
      <div class="training-meta">
        <span class="domain-chip">{{ domainLabels[currentItem.domain as keyof typeof domainLabels] ?? currentItem.domain }}</span>
        <span>{{ currentItem.estimatedMinutes }} 分钟</span>
        <span v-if="!isTaskImplemented(currentItem.taskSlug)" class="badge-preview">预览</span>
      </div>
      <h2>{{ currentTask.name }}</h2>
      <p>{{ currentTask.description }}</p>

      <component
        :is="currentComponent"
        :key="currentItem.id"
        :config="currentItem.config"
        @trial="onTrial"
        @complete="onTaskComplete"
      />

      <dl v-if="currentTaskTrials.length > 0" class="score-row" data-testid="task-score">
        <div>
          <dt>试次</dt>
          <dd>{{ currentScore.totalCount }}</dd>
        </div>
        <div>
          <dt>正确</dt>
          <dd>{{ currentScore.correctCount }}</dd>
        </div>
        <div>
          <dt>中位反应</dt>
          <dd>{{ currentScore.medianReactionMs ?? 0 }} ms</dd>
        </div>
      </dl>
    </section>

    <section v-else-if="isComplete" class="training-panel complete-panel" data-testid="session-complete">
      <h2>今天已完成</h2>
      <p>已记录本次训练。趋势页会显示个人完成情况和谨慎反馈。</p>
      <button v-if="!useApi" class="secondary-action" type="button" @click="store.rebuildPlan()">
        生成新计划
      </button>
    </section>
  </section>
</template>
