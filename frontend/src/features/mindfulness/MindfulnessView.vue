<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";

import { useMindfulnessStore } from "./useMindfulnessStore";

const mindfulness = useMindfulnessStore();
const currentPhase = ref<"inhale" | "hold" | "exhale">("inhale");
const phaseTimer = ref<number | null>(null);
const cycleCount = ref(0);
const focusLost = ref(0);
const isFocused = ref(true);

const phases = [
  { name: "吸气", duration: 4000, class: "inhale" },
  { name: "屏息", duration: 4000, class: "hold" },
  { name: "呼气", duration: 6000, class: "exhale" },
];

let phaseIndex = 0;

function startBreathing() {
  mindfulness.startBreathingSession();
  runPhase();
}

function runPhase() {
  if (phaseIndex >= phases.length) {
    phaseIndex = 0;
    cycleCount.value += 1;
    mindfulness.incrementBreathCycle();
  }

  const phase = phases[phaseIndex];
  currentPhase.value = phase.class as "inhale" | "hold" | "exhale";

  phaseTimer.value = window.setTimeout(() => {
    phaseIndex += 1;
    runPhase();
  }, phase.duration);
}

function stopBreathing() {
  if (phaseTimer.value) {
    clearTimeout(phaseTimer.value);
    phaseTimer.value = null;
  }
  mindfulness.completeSession();
}

function handleFocusLoss() {
  isFocused.value = false;
  focusLost.value += 1;
  mindfulness.recordFocusEvent(false);
}

function handleFocusGain() {
  isFocused.value = true;
  mindfulness.recordFocusEvent(true);
}

onMounted(() => {
  window.addEventListener("blur", handleFocusLoss);
  window.addEventListener("focus", handleFocusGain);
});

onUnmounted(() => {
  if (phaseTimer.value) {
    clearTimeout(phaseTimer.value);
  }
  window.removeEventListener("blur", handleFocusLoss);
  window.removeEventListener("focus", handleFocusGain);
});
</script>

<template>
  <section class="mindfulness-view" data-testid="mindfulness-view">
    <h2>🧘 正念与呼吸训练</h2>

    <!-- Breathing Exercise -->
    <div class="breathing-card" data-testid="breathing-card">
      <h3>🌬️ 4-4-6 呼吸法</h3>
      <p class="instruction">跟随圆圈的节奏进行深呼吸，专注于每一次呼吸。</p>

      <div class="breath-circle" :class="currentPhase">
        <span class="breath-text">{{ currentPhase === 'inhale' ? '吸气' : currentPhase === 'hold' ? '屏息' : '呼气' }}</span>
      </div>

      <div class="breath-stats">
        <span>已完成循环：{{ cycleCount }}</span>
        <span>注意力分散：{{ focusLost }} 次</span>
      </div>

      <button class="primary-action" @click="startBreathing">开始练习</button>
      <button class="secondary-action" @click="stopBreathing">结束练习</button>
    </div>

    <!-- Body Scan -->
    <div class="bodyscan-card" data-testid="bodyscan-card">
      <h3>🫁 身体扫描</h3>
      <p class="instruction">依次关注身体的每个部位，从脚趾到头顶，觉察感受而不评判。</p>
      <div class="body-parts">
        <div v-for="part in ['脚趾', '脚踝', '小腿', '大腿', '腹部', '胸部', '肩膀', '手臂', '手部', '颈部', '面部', '头顶']" :key="part" class="body-part">
          <span>{{ part }}</span>
        </div>
      </div>
      <button class="primary-action">开始扫描</button>
    </div>

    <!-- Summary -->
    <div v-if="mindfulness.phase === 'complete'" class="summary-card" data-testid="breathing-summary">
      <h3>✅ 练习完成</h3>
      <div class="summary-stats">
        <div class="stat">
          <span class="stat-label">呼吸循环</span>
          <span class="stat-value">{{ mindfulness.breathCycle }}</span>
        </div>
        <div class="stat">
          <span class="stat-label">总呼吸次数</span>
          <span class="stat-value">{{ mindfulness.totalBreaths }}</span>
        </div>
        <div class="stat">
          <span class="stat-label">专注度评分</span>
          <span class="stat-value">{{ mindfulness.focusScore }}</span>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.mindfulness-view {
  max-width: 600px;
  margin: 0 auto;
  padding: 2rem;
}

.breathing-card,
.bodyscan-card {
  background-color: #f8f9fa;
  border-radius: 12px;
  padding: 1.5rem;
  margin-bottom: 1.5rem;
  text-align: center;
}

.instruction {
  color: #6c757d;
  font-size: 0.9rem;
  margin-bottom: 1.5rem;
}

.breath-circle {
  width: 150px;
  height: 150px;
  border-radius: 50%;
  margin: 2rem auto;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.5s ease, background-color 0.5s ease;
}

.breath-circle.inhale {
  transform: scale(1.3);
  background-color: #4caf50;
}

.breath-circle.hold {
  transform: scale(1.3);
  background-color: #2196f3;
}

.breath-circle.exhale {
  transform: scale(1);
  background-color: #ff9800;
}

.breath-text {
  color: white;
  font-size: 1.25rem;
  font-weight: 700;
}

.breath-stats {
  display: flex;
  justify-content: space-around;
  margin: 1rem 0;
  color: #6c757d;
}

.body-parts {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.5rem;
  margin: 1.5rem 0;
}

.body-part {
  padding: 0.5rem;
  background: white;
  border-radius: 8px;
  font-size: 0.875rem;
}

.summary-card {
  background: linear-gradient(135deg, #667eea, #764ba2);
  color: white;
  border-radius: 12px;
  padding: 1.5rem;
  text-align: center;
}

.summary-stats {
  display: flex;
  justify-content: space-around;
  margin-top: 1rem;
}

.stat {
  text-align: center;
}

.stat-label {
  display: block;
  font-size: 0.875rem;
  opacity: 0.8;
}

.stat-value {
  display: block;
  font-size: 1.5rem;
  font-weight: 700;
}
</style>
