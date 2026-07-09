<script setup lang="ts">
import { computed, watch } from "vue";

import { domainLabels } from "../../shared/domainLabels";
import { useApiSession } from "../../shared/useApiSession";
import { useAuthStore } from "../../shared/useAuthStore";
import { useTrainingStore } from "../../shared/useTrainingStore";
import type { CognitiveDomain } from "../../task-runtime/types";

const auth = useAuthStore();
const store = useTrainingStore();
const apiSession = useApiSession();

const useApi = computed(() => auth.isAuthenticated);

// Local provisional index (guest). The API path uses the backend score (FR-14).
const localLiteScore = computed(() => 50 + store.completedSessions * 3 + store.progressPercent * 0.2);

const liteScore = computed(() =>
  useApi.value ? apiSession.progress.value?.brain_health_lite.score ?? 0 : Math.round(localLiteScore.value),
);
const completedSessions = computed(() =>
  useApi.value ? apiSession.progress.value?.completed_sessions ?? 0 : store.completedSessions,
);
const disclaimer = computed(() =>
  useApi.value
    ? apiSession.progress.value?.brain_health_lite.disclaimer
    : "仅用于个人趋势跟踪，不显示疾病风险、智商或临床结论。",
);

const trends = computed(() => {
  if (useApi.value && apiSession.progress.value) {
    return apiSession.progress.value.domains.map((row) => ({
      domain: row.domain,
      label: domainLabels[row.domain as CognitiveDomain] ?? row.domain,
      hasData: row.accuracy !== null && row.trial_count > 0,
      value: Math.round((row.accuracy ?? 0) * 100),
      detail: `${row.trial_count} 试次`,
    }));
  }
  return (Object.keys(domainLabels) as CognitiveDomain[]).map((domain) => ({
    domain,
    label: domainLabels[domain],
    hasData: store.completedSessions > 0,
    value: store.progressPercent,
    detail: "",
  }));
});

watch(
  () => auth.isAuthenticated,
  (authenticated) => {
    if (authenticated) {
      void apiSession.loadProgress();
    }
  },
  { immediate: true },
);
</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">Brain Health Lite</p>
        <h1>趋势</h1>
      </div>
    </header>

    <section class="summary-band">
      <div>
        <span class="metric-value">{{ liteScore }}</span>
        <span class="metric-label">个人趋势指数</span>
      </div>
      <div>
        <span class="metric-value">{{ completedSessions }}</span>
        <span class="metric-label">完成会话</span>
      </div>
      <div>
        <span class="metric-value">{{ store.progressPercent }}%</span>
        <span class="metric-label">今日进度</span>
      </div>
    </section>

    <section class="trend-list" aria-label="趋势状态">
      <div v-for="trend in trends" :key="trend.domain" class="trend-row">
        <span :id="`trend-label-${trend.domain}`">{{ trend.label }}</span>
        <progress
          v-if="trend.hasData"
          max="100"
          :value="trend.value"
          :aria-labelledby="`trend-label-${trend.domain}`"
        />
        <span v-else class="trend-empty" :data-testid="`trend-empty-${trend.domain}`">
          数据不足
        </span>
        <small v-if="trend.detail" class="trend-detail">{{ trend.detail }}</small>
      </div>
    </section>

    <p class="disclaimer">{{ disclaimer }}</p>
  </section>
</template>
