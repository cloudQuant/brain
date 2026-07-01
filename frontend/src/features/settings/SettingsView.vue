<script setup lang="ts">
import { useTrainingStore } from "../../shared/useTrainingStore";

const store = useTrainingStore();
</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">Preference</p>
        <h1>设置</h1>
      </div>
    </header>

    <section class="settings-panel">
      <label class="toggle-row">
        <span>
          <strong>轻量训练</strong>
          <small>约 8-10 分钟，适合疲劳或时间不足时</small>
        </span>
        <input
          type="checkbox"
          :checked="store.lightMode"
          @change="store.setLightMode(($event.target as HTMLInputElement).checked)"
        />
      </label>
      <label class="toggle-row">
        <span>
          <strong>减少动画</strong>
          <small>训练反馈不依赖快速动效</small>
        </span>
        <input type="checkbox" />
      </label>
      <label class="toggle-row">
        <span>
          <strong>声音提示</strong>
          <small>音频任务保留视觉替代</small>
        </span>
        <input type="checkbox" checked />
      </label>
    </section>
  </section>
</template>
