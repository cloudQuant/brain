<script setup lang="ts">
import { computed } from "vue";

import { domainLabels } from "../../shared/domainLabels";
import { useTrainingStore } from "../../shared/useTrainingStore";
import { taskBySlug } from "../../task-runtime/registry";

const emit = defineEmits<{ start: [] }>();
const store = useTrainingStore();

const statusText = computed(() =>
  store.plan.status === "completed" ? "今天已完成" : `剩余 ${store.remainingMinutes} 分钟`,
);
</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">每日 10-15 分钟</p>
        <h1>今日训练</h1>
      </div>
      <button class="primary-action" data-testid="start-training" type="button" @click="emit('start')">
        开始训练
      </button>
    </header>

    <section class="summary-band" data-testid="today-summary" aria-label="今日概览">
      <div>
        <span class="metric-value">{{ store.plan.estimatedMinutes }}</span>
        <span class="metric-label">分钟计划</span>
      </div>
      <div>
        <span class="metric-value">{{ store.progressPercent }}%</span>
        <span class="metric-label">{{ statusText }}</span>
      </div>
      <div>
        <span class="metric-value">{{ store.plan.items.length }}</span>
        <span class="metric-label">训练任务</span>
      </div>
    </section>

    <section class="task-grid" aria-label="今日任务">
      <article v-for="item in store.plan.items" :key="item.id" class="task-card" data-testid="task-card">
        <div class="task-card-header">
          <span class="domain-chip">{{ domainLabels[item.domain] }}</span>
          <span class="task-minutes">{{ item.estimatedMinutes }} 分钟</span>
        </div>
        <h2>{{ taskBySlug(item.taskSlug)?.name }}</h2>
        <p>{{ taskBySlug(item.taskSlug)?.description }}</p>
      </article>
    </section>

    <p class="disclaimer">仅用于个人趋势跟踪，不用于诊断、治疗或疾病风险判断。</p>
  </section>
</template>
