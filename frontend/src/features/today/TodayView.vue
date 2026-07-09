<script setup lang="ts">
import { computed, watch } from "vue";

import { domainLabels } from "../../shared/domainLabels";
import { useApiSession } from "../../shared/useApiSession";
import { useAuthStore } from "../../shared/useAuthStore";
import { useTrainingStore } from "../../shared/useTrainingStore";
import { taskBySlug } from "../../task-runtime/registry";
import type { CognitiveDomain } from "../../task-runtime/types";

const emit = defineEmits<{ start: [] }>();
const auth = useAuthStore();
const store = useTrainingStore();
const apiSession = useApiSession();

const useApi = computed(() => auth.isAuthenticated);

interface PlanCard {
  id: string;
  taskSlug: string;
  domain: CognitiveDomain | string;
  estimatedMinutes: number;
}

const cards = computed<PlanCard[]>(() => {
  if (useApi.value) {
    return (apiSession.plan.value?.items ?? []).map((item) => ({
      id: item.id,
      taskSlug: item.task_slug,
      domain: item.domain,
      estimatedMinutes: item.estimated_minutes,
    }));
  }
  return store.plan.items.map((item) => ({
    id: item.id,
    taskSlug: item.taskSlug,
    domain: item.domain,
    estimatedMinutes: item.estimatedMinutes,
  }));
});

const estimatedMinutes = computed(() =>
  useApi.value ? apiSession.plan.value?.estimated_minutes ?? 0 : store.plan.estimatedMinutes,
);
const statusText = computed(() =>
  store.plan.status === "completed" ? "今天已完成" : `剩余 ${store.remainingMinutes} 分钟`,
);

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
      <button class="primary-action" data-testid="start-training" type="button" @click="emit('start')">
        开始训练
      </button>
    </header>

    <section class="summary-band" data-testid="today-summary" aria-label="今日概览">
      <div>
        <span class="metric-value">{{ estimatedMinutes }}</span>
        <span class="metric-label">分钟计划</span>
      </div>
      <div>
        <span class="metric-value">{{ store.progressPercent }}%</span>
        <span class="metric-label">{{ statusText }}</span>
      </div>
      <div>
        <span class="metric-value">{{ cards.length }}</span>
        <span class="metric-label">训练任务</span>
      </div>
    </section>

    <section class="task-grid" aria-label="今日任务">
      <article v-for="card in cards" :key="card.id" class="task-card" data-testid="task-card">
        <div class="task-card-header">
          <span class="domain-chip">{{ domainLabels[card.domain as keyof typeof domainLabels] ?? card.domain }}</span>
          <span class="task-minutes">{{ card.estimatedMinutes }} 分钟</span>
        </div>
        <h2>{{ taskBySlug(card.taskSlug)?.name }}</h2>
        <p>{{ taskBySlug(card.taskSlug)?.description }}</p>
      </article>
    </section>

    <p class="disclaimer">仅用于个人趋势跟踪，不用于诊断、治疗或疾病风险判断。</p>
  </section>
</template>
