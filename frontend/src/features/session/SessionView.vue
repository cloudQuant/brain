<script setup lang="ts">
import { computed, ref } from "vue";

import { domainLabels } from "../../shared/domainLabels";
import { useTrainingStore } from "../../shared/useTrainingStore";
import { scoreTrials } from "../../task-runtime/scoring";
import { taskBySlug } from "../../task-runtime/registry";
import type { TrialRecord } from "../../task-runtime/types";

const store = useTrainingStore();
const localTrials = ref<TrialRecord[]>([]);

const currentItem = computed(() =>
  store.plan.items.find((item) => !store.completedTaskSlugs.includes(item.taskSlug)),
);
const currentTask = computed(() => (currentItem.value ? taskBySlug(currentItem.value.taskSlug) : undefined));
const currentScore = computed(() => scoreTrials(localTrials.value));

function recordTrial(correct: boolean) {
  localTrials.value.push({
    trialIndex: localTrials.value.length + 1,
    stimulus: { taskSlug: currentItem.value?.taskSlug },
    response: { source: "local-session-shell" },
    correct,
    reactionMs: correct ? 760 : 1280,
  });
}

function completeCurrentTask() {
  if (!currentItem.value) {
    return;
  }
  store.completeTask(currentItem.value.taskSlug);
  localTrials.value = [];
}
</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">Session Shell</p>
        <h1>训练</h1>
      </div>
      <span class="progress-pill">{{ store.progressPercent }}%</span>
    </header>

    <section v-if="currentItem && currentTask" class="training-panel">
      <div class="training-meta">
        <span class="domain-chip">{{ domainLabels[currentItem.domain] }}</span>
        <span>{{ currentItem.estimatedMinutes }} 分钟</span>
      </div>
      <h2>{{ currentTask.name }}</h2>
      <p>{{ currentTask.description }}</p>

      <div class="trial-controls" aria-label="试次记录">
        <button class="secondary-action" type="button" @click="recordTrial(true)">记一次正确</button>
        <button class="secondary-action danger" type="button" @click="recordTrial(false)">记一次错误</button>
        <button class="primary-action" type="button" @click="completeCurrentTask">完成本任务</button>
      </div>

      <dl class="score-row">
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

    <section v-else class="training-panel complete-panel">
      <h2>今天已完成</h2>
      <p>已记录本次训练。趋势页会显示个人完成情况和谨慎反馈。</p>
      <button class="secondary-action" type="button" @click="store.rebuildPlan()">生成新计划</button>
    </section>
  </section>
</template>
