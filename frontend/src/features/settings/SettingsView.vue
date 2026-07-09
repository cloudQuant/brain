<script setup lang="ts">
import { useTrainingStore } from "../../shared/useTrainingStore";

const store = useTrainingStore();

function onToggle(storeSetter: (value: boolean) => void, event: Event) {
  storeSetter((event.target as HTMLInputElement).checked);
}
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
          data-testid="light-mode-toggle"
          type="checkbox"
          :checked="store.lightMode"
          @change="onToggle(store.setLightMode, $event)"
        />
      </label>
      <label class="toggle-row">
        <span>
          <strong>减少动画</strong>
          <small>训练反馈不依赖快速动效，并跟随系统的减少动画偏好</small>
        </span>
        <input
          data-testid="reduced-motion-toggle"
          type="checkbox"
          :checked="store.reducedMotion"
          @change="onToggle(store.setReducedMotion, $event)"
        />
      </label>
      <label class="toggle-row">
        <span>
          <strong>声音提示</strong>
          <small>音频任务保留视觉替代方案</small>
        </span>
        <input
          data-testid="sound-toggle"
          type="checkbox"
          :checked="store.soundEnabled"
          @change="onToggle(store.setSoundEnabled, $event)"
        />
      </label>
    </section>

    <section class="settings-panel">
      <div class="toggle-row">
        <span>
          <strong>清除本地数据</strong>
          <small>清空本机保存的今日进度与偏好（仅影响本浏览器）</small>
        </span>
        <button
          class="secondary-action danger"
          data-testid="reset-local-data"
          type="button"
          @click="store.resetAll()"
        >
          清除
        </button>
      </div>
    </section>
  </section>
</template>
