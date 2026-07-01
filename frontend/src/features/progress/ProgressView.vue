<script setup lang="ts">
import { computed } from "vue";

import { useTrainingStore } from "../../shared/useTrainingStore";

const store = useTrainingStore();
const liteScore = computed(() => 50 + store.completedSessions * 3 + store.progressPercent * 0.2);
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
      <div class="trend-row">
        <span>工作记忆</span>
        <progress max="100" :value="Math.max(20, store.progressPercent)" />
      </div>
      <div class="trend-row">
        <span>注意控制</span>
        <progress max="100" :value="Math.max(25, store.progressPercent)" />
      </div>
      <div class="trend-row">
        <span>处理速度</span>
        <progress max="100" :value="Math.max(18, store.progressPercent)" />
      </div>
      <div class="trend-row">
        <span>延迟回忆</span>
        <progress max="100" :value="Math.max(15, store.progressPercent)" />
      </div>
    </section>

    <p class="disclaimer">仅用于个人趋势跟踪，不显示疾病风险、智商或临床结论。</p>
  </section>
</template>
