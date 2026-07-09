<script setup lang="ts">
import { computed, ref } from "vue";

import { domainLabels } from "../../shared/domainLabels";
import { useTrainingStore } from "../../shared/useTrainingStore";
import { scoreTrials } from "../../task-runtime/scoring";
import { getTaskComponent, isTaskImplemented } from "../../task-runtime/task-components";
import { taskBySlug } from "../../task-runtime/registry";
import type { TrialRecord } from "../../task-runtime/types";

const store = useTrainingStore();
const currentTaskTrials = ref<TrialRecord[]>([]);

const currentItem = computed(() =>
  store.plan.items.find((item) => !store.completedTaskSlugs.includes(item.taskSlug)),
);
const currentTask = computed(() =>
  currentItem.value ? taskBySlug(currentItem.value.taskSlug) : undefined,
);
const currentComponent = computed(() =>
  currentItem.value ? getTaskComponent(currentItem.value.taskSlug) : null,
);
const currentScore = computed(() => scoreTrials(currentTaskTrials.value));

function onTrial(trial: TrialRecord) {
  currentTaskTrials.value = [...currentTaskTrials.value, trial];
}

function onTaskComplete() {
  // The component's emitted trials equal currentTaskTrials (accumulated via
  // onTrial), so we just advance the plan. Trial-level data is not persisted
  // in this iteration (FR-6 covers task-level resume only).
  if (currentItem.value) {
    store.completeTask(currentItem.value.taskSlug);
  }
  currentTaskTrials.value = [];
}
</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">Session Shell</p>
        <h1>训练</h1>
      </div>
      <span class="progress-pill" data-testid="session-progress">{{ store.progressPercent }}%</span>
    </header>

    <section
      v-if="currentItem && currentTask && currentComponent"
      class="training-panel"
      data-testid="training-panel"
    >
      <div class="training-meta">
        <span class="domain-chip">{{ domainLabels[currentItem.domain] }}</span>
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

    <section v-else class="training-panel complete-panel" data-testid="session-complete">
      <h2>今天已完成</h2>
      <p>已记录本次训练。趋势页会显示个人完成情况和谨慎反馈。</p>
      <button class="secondary-action" type="button" @click="store.rebuildPlan()">生成新计划</button>
    </section>
  </section>
</template>
