<script setup lang="ts">
import { computed } from "vue";

import { domainLabels } from "../../shared/domainLabels";
import { useTrainingStore } from "../../shared/useTrainingStore";
import type { CognitiveDomain } from "../../task-runtime/types";

const store = useTrainingStore();

// Provisional index from completion signals only. Real per-domain performance
// trends arrive with telemetry in a later iteration (FR-14); this is clearly a
// personal-progress proxy, never a medical score.
const liteScore = computed(() => 50 + store.completedSessions * 3 + store.progressPercent * 0.2);

const trends = computed(() =>
  (Object.keys(domainLabels) as CognitiveDomain[]).map((domain) => ({
    domain,
    label: domainLabels[domain],
    hasData: store.completedSessions > 0,
    value: store.progressPercent,
  })),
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
        <span class="metric-value">{{ Math.round(liteScore) }}</span>
        <span class="metric-label">个人趋势指数</span>
      </div>
      <div>
        <span class="metric-value">{{ store.completedSessions }}</span>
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
        <span
          v-else
          class="trend-empty"
          :data-testid="`trend-empty-${trend.domain}`"
        >
          数据不足
        </span>
      </div>
    </section>

    <p class="disclaimer">仅用于个人趋势跟踪，不显示疾病风险、智商或临床结论。</p>
  </section>
</template>
