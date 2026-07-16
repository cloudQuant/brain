<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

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

const props = defineProps<{ selectedTaskSlug?: string | null }>();
const emit = defineEmits<{ pause: []; "selected-task-complete": [] }>();
const auth = useAuthStore();
const store = useTrainingStore();
const apiSession = useApiSession();
const currentTaskTrials = ref<TrialRecord[]>([]);
const error = ref<string | null>(null);

const useApi = computed(() => auth.isAuthenticated);

const currentItem = computed<CurrentItem | null>(() => {
  if (useApi.value) {
    const selectedItem =
      props.selectedTaskSlug && !apiSession.completedTaskSlugs.value.includes(props.selectedTaskSlug)
        ? apiSession.plan.value?.items.find((item) => item.task_slug === props.selectedTaskSlug)
        : undefined;
    const item = selectedItem ?? apiSession.currentItem.value;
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
  const selectedItem =
    props.selectedTaskSlug && !store.completedTaskSlugs.includes(props.selectedTaskSlug)
      ? store.plan.items.find((item) => item.taskSlug === props.selectedTaskSlug)
      : undefined;
  const local =
    selectedItem ?? store.plan.items.find((item) => !store.completedTaskSlugs.includes(item.taskSlug));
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
  const completedScore = scoreTrials(currentTaskTrials.value);
  let completed = false;
  try {
    if (useApi.value) {
      await apiSession.completeTask(item.taskSlug);
    } else {
      store.recordTaskScore({
        taskSlug: item.taskSlug,
        completedAt: new Date().toISOString(),
        correctCount: completedScore.correctCount,
        totalCount: completedScore.totalCount,
        accuracy: completedScore.accuracy,
        medianReactionMs: completedScore.medianReactionMs,
      });
      store.completeTask(item.taskSlug);
    }
    completed = true;
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : "提交失败，请重试。";
  }
  if (completed && props.selectedTaskSlug === item.taskSlug) {
    emit("selected-task-complete");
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
    // Eagerly start-or-resume the session so resumed task_runs rehydrate
    // before currentItem resolves - this prevents the startTask watcher from
    // targeting a completed task. ensureSession is idempotent and race-guarded.
    await apiSession.ensureSession();
  } catch (exc) {
    error.value = exc instanceof Error ? exc.message : "无法加载训练计划。";
  }
}

/** FR-6: pause the in-progress session (flushes mid-task trials) and return
 * to the Today screen, where it can be resumed later today. */
async function onPause() {
  if (useApi.value) {
    try {
      await apiSession.interruptSession();
    } catch {
      // Best-effort: the session is still resumable even if interrupt failed.
    }
  }
  emit("pause");
}

function handleBeforeUnload() {
  // Fire-and-forget: a reload/close mid-session leaves the session resumable.
  if (useApi.value) {
    void apiSession.interruptSession();
  }
}

onMounted(() => {
  window.addEventListener("beforeunload", handleBeforeUnload);
});
onBeforeUnmount(() => {
  window.removeEventListener("beforeunload", handleBeforeUnload);
});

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
  // Always clear trials when switching tasks to prevent memory buildup
  currentTaskTrials.value = [];

  if (useApi.value && item) {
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
        :resume-offset="useApi ? apiSession.resumeOffsetFor(currentItem.taskSlug) : 0"
        @trial="onTrial"
        @complete="onTaskComplete"
        @skip="onPause"
      />

      <button
        v-if="useApi"
        class="secondary-action"
        data-testid="session-pause"
        type="button"
        @click="onPause"
      >
        暂停并保存
      </button>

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
