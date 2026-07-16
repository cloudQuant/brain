<script setup lang="ts">
import { onMounted, ref } from "vue";

import { useWellbeingStore } from "./useWellbeingStore";

const wellbeing = useWellbeingStore();
const moodScore = ref(3);
const energyLevel = ref(3);
const stressLevel = ref(3);
const sleepHours = ref<number | null>(7);
const sleepQuality = ref<number | null>(null);
const tags = ref<string[]>([]);
const note = ref("");

const moodOptions = [
  { value: 1, label: "😫 非常差", color: "#dc3545" },
  { value: 2, label: "😕 较差", color: "#fd7e14" },
  { value: 3, label: "😐 一般", color: "#ffc107" },
  { value: 4, label: "🙂 较好", color: "#28a745" },
  { value: 5, label: "😊 很好", color: "#20c997" },
];

const tagOptions = ["运动", "冥想", "加班", "社交", "旅行", "阅读", "音乐", "家庭"];

function toggleTag(tag: string) {
  tags.value = tags.value.includes(tag)
    ? tags.value.filter((t) => t !== tag)
    : [...tags.value, tag];
}

async function submitMood() {
  await wellbeing.logMood({
    mood_score: moodScore.value,
    energy_level: energyLevel.value,
    stress_level: stressLevel.value,
    sleep_hours: sleepHours.value,
    sleep_quality: sleepQuality.value,
    tags: tags.value,
    note: note.value || null,
  });
  // Reset form
  moodScore.value = 3;
  energyLevel.value = 3;
  stressLevel.value = 3;
  sleepHours.value = 7;
  sleepQuality.value = null;
  tags.value = [];
  note.value = "";
}

onMounted(() => {
  wellbeing.loadHistory();
});
</script>

<template>
  <section class="wellbeing-view" data-testid="wellbeing-view">
    <h2>🌿 情绪与身心健康</h2>

    <!-- Log Mood Form -->
    <div class="mood-form" data-testid="mood-form">
      <h3>记录当前状态</h3>

      <div class="mood-selector">
        <label>心情如何？</label>
        <div class="mood-options">
          <button
            v-for="option in moodOptions"
            :key="option.value"
            type="button"
            :class="{ active: moodScore === option.value }"
            :style="{ borderColor: option.color }"
            @click="moodScore = option.value"
          >
            {{ option.label }}
          </button>
        </div>
      </div>

      <div class="field-group">
        <label>
          精力水平（1-5）
          <input v-model.number="energyLevel" type="range" min="1" max="5" />
          <span>{{ energyLevel }}</span>
        </label>
      </div>

      <div class="field-group">
        <label>
          压力水平（1-5）
          <input v-model.number="stressLevel" type="range" min="1" max="5" />
          <span>{{ stressLevel }}</span>
        </label>
      </div>

      <div class="field-group">
        <label>
          昨晚睡眠（小时）
          <input v-model.number="sleepHours" type="number" min="0" max="24" step="0.5" />
        </label>
      </div>

      <div class="field-group">
        <label>
          睡眠质量（1-5）
          <select v-model.number="sleepQuality">
            <option :value="null">未记录</option>
            <option v-for="i in 5" :key="i" :value="i">{{ i }} 星</option>
          </select>
        </label>
      </div>

      <div class="field-group">
        <label>标签</label>
        <div class="tag-cloud">
          <button
            v-for="tag in tagOptions"
            :key="tag"
            type="button"
            :class="{ active: tags.includes(tag) }"
            @click="toggleTag(tag)"
          >
            {{ tag }}
          </button>
        </div>
      </div>

      <div class="field-group">
        <label>
          备注（可选）
          <textarea v-model="note" rows="2" placeholder="今天发生了什么特别的事？" />
        </label>
      </div>

      <button class="primary-action" @click="submitMood">记录</button>
    </div>

    <!-- Mood History -->
    <div v-if="wellbeing.moodHistory" class="mood-history">
      <h3>近期趋势</h3>
      <div class="stats-grid">
        <div class="stat-card">
          <span class="stat-label">平均心情</span>
          <span class="stat-value">{{ wellbeing.moodHistory.average_mood.toFixed(1) }}</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">平均精力</span>
          <span class="stat-value">{{ wellbeing.moodHistory.average_energy.toFixed(1) }}</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">平均压力</span>
          <span class="stat-value">{{ wellbeing.moodHistory.average_stress.toFixed(1) }}</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">平均睡眠</span>
          <span class="stat-value">{{
            wellbeing.moodHistory.average_sleep_hours
              ? wellbeing.moodHistory.average_sleep_hours.toFixed(1) + "h"
              : "-"
          }}</span>
        </div>
      </div>
      <p class="trend-indicator">
        趋势：<strong :class="wellbeing.moodHistory.trend">{{
          wellbeing.moodHistory.trend === "improving"
            ? "📈 改善中"
            : wellbeing.moodHistory.trend === "declining"
              ? "📉 下降中"
              : "➡️ 稳定"
        }}</strong>
      </p>
    </div>

    <p v-if="wellbeing.error" class="error-msg" data-testid="wellbeing-error">{{ wellbeing.error }}</p>
  </section>
</template>

<style scoped>
.wellbeing-view {
  max-width: 600px;
  margin: 0 auto;
  padding: 2rem;
}

.mood-form {
  background-color: #f8f9fa;
  border-radius: 12px;
  padding: 1.5rem;
  margin-bottom: 1.5rem;
}

.mood-options {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin-top: 0.5rem;
}

.mood-options button {
  background: none;
  border: 2px solid #dee2e6;
  border-radius: 8px;
  padding: 0.5rem 1rem;
  cursor: pointer;
  text-align: left;
  transition: all 0.2s ease;
}

.mood-options button.active {
  border-color: currentColor;
  background-color: #f0f0f0;
}

.field-group {
  margin-bottom: 1rem;
}

.field-group label {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-weight: 500;
}

.tag-cloud {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.5rem;
}

.tag-cloud button {
  background: none;
  border: 1px solid #dee2e6;
  border-radius: 16px;
  padding: 0.25rem 0.75rem;
  cursor: pointer;
  font-size: 0.875rem;
}

.tag-cloud button.active {
  background-color: #4caf50;
  color: white;
  border-color: #4caf50;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1rem;
  margin-bottom: 1rem;
}

.stat-card {
  background-color: #f8f9fa;
  border-radius: 8px;
  padding: 1rem;
  text-align: center;
}

.stat-label {
  display: block;
  font-size: 0.875rem;
  color: #6c757d;
  margin-bottom: 0.25rem;
}

.stat-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #495057;
}

.trend-indicator {
  text-align: center;
  font-size: 1.125rem;
}

.error-msg {
  color: #dc3545;
  margin-top: 1rem;
  text-align: center;
}
</style>
