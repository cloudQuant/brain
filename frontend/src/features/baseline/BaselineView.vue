<script setup lang="ts">
import { onMounted, ref } from "vue";

import { useBaselineStore } from "./useBaselineStore";

const baseline = useBaselineStore();

const step = ref<"intro" | "running" | "results">("intro");
const selfReport = ref({
  sleepHours: 7,
  exerciseFrequency: "moderate",
  stressLevel: 3,
});

async function startAssessment() {
  step.value = "running";
  // In a real implementation, this would launch actual baseline tasks
  // For now, we simulate completion
  await new Promise((resolve) => setTimeout(resolve, 1000));
  await baseline.submitResults(
    [
      { task_slug: "stroop", accuracy: 0.85, median_reaction_ms: 450, total_trials: 20 },
      { task_slug: "nback", accuracy: 0.72, median_reaction_ms: 600, total_trials: 15 },
      { task_slug: "schulte", accuracy: 0.90, median_reaction_ms: 380, total_trials: 10 },
    ],
    selfReport.value,
  );
  step.value = "results";
  await baseline.loadProfile();
}

onMounted(() => {
  baseline.loadProfile().then((_) => {
    if (baseline.profile?.baseline_status === "complete") {
      step.value = "results";
    }
  });
});
</script>

<template>
  <section class="baseline-view" data-testid="baseline-view">
    <!-- Intro Step -->
    <div v-if="step === 'intro'" class="baseline-intro">
      <h2>🧠 认知基线评估</h2>
      <p>
        基线评估帮助我们了解您当前的认知能力水平，从而为您定制个性化的训练计划。
        这大约需要 15-20 分钟。
      </p>
      <div class="disclaimer-box">
        <p><strong>⚠️ 免责声明</strong></p>
        <p>这不是医疗诊断，仅用于个性化起始难度。请勿将此结果用于自我诊断或替代专业医疗建议。</p>
      </div>
      <div class="self-report-section">
        <h3>自我报告（可选）</h3>
        <label>
          平均睡眠时长（小时）
          <input v-model.number="selfReport.sleepHours" type="number" min="0" max="24" />
        </label>
        <label>
          运动频率
          <select v-model="selfReport.exerciseFrequency">
            <option value="none">不运动</option>
            <option value="light">轻度</option>
            <option value="moderate">中等</option>
            <option value="heavy">重度</option>
          </select>
        </label>
        <label>
          当前压力水平（1-5）
          <input v-model.number="selfReport.stressLevel" type="range" min="1" max="5" />
          <span>{{ selfReport.stressLevel }}</span>
        </label>
      </div>
      <button class="primary-action" @click="startAssessment">开始评估</button>
    </div>

    <!-- Running Step -->
    <div v-if="step === 'running'" class="baseline-running">
      <h2>正在评估...</h2>
      <p>正在进行认知任务测试，请稍候。</p>
      <div class="spinner" data-testid="baseline-spinner"></div>
    </div>

    <!-- Results Step -->
    <div v-if="step === 'results'" class="baseline-results">
      <h2>✅ 评估完成</h2>
      <div v-if="baseline.profile" class="profile-card">
        <h3>您的认知画像</h3>
        <div v-for="(score, domain) in baseline.profile.domain_scores" :key="domain" class="domain-score">
          <span class="domain-label">{{ domain }}</span>
          <div class="score-bar">
            <div
              class="score-fill"
              :style="{ width: `${Math.min(score * 100, 100)}%` }"
            ></div>
          </div>
          <span class="score-value">{{ score.toFixed(2) }}</span>
        </div>
        <p class="disclaimer">{{ baseline.profile.disclaimer }}</p>
      </div>
      <div v-else class="no-profile">
        <p>基线结果正在生成中，请稍后再试。</p>
      </div>
      <button class="primary-action" @click="$emit('complete')">完成</button>
    </div>

    <p v-if="baseline.error" class="error-msg" data-testid="baseline-error">{{ baseline.error }}</p>
  </section>
</template>

<style scoped>
.baseline-view {
  max-width: 600px;
  margin: 0 auto;
  padding: 2rem;
}

.baseline-intro,
.baseline-running,
.baseline-results {
  text-align: center;
}

.disclaimer-box {
  background-color: #fff3cd;
  border: 1px solid #ffc107;
  border-radius: 8px;
  padding: 1rem;
  margin: 1.5rem 0;
  text-align: left;
}

.self-report-section {
  text-align: left;
  margin: 1.5rem 0;
}

.self-report-section label {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin-bottom: 1rem;
}

.profile-card {
  background-color: #f8f9fa;
  border-radius: 12px;
  padding: 1.5rem;
  margin: 1.5rem 0;
  text-align: left;
}

.domain-score {
  display: flex;
  align-items: center;
  gap: 1rem;
  margin-bottom: 0.75rem;
}

.domain-label {
  min-width: 100px;
  font-weight: 600;
}

.score-bar {
  flex: 1;
  height: 12px;
  background-color: #dee2e6;
  border-radius: 6px;
  overflow: hidden;
}

.score-fill {
  height: 100%;
  background: linear-gradient(90deg, #4caf50, #8bc34a);
  border-radius: 6px;
  transition: width 0.5s ease;
}

.score-value {
  min-width: 40px;
  font-weight: 600;
  color: #4caf50;
}

.spinner {
  width: 40px;
  height: 40px;
  border: 4px solid #f3f3f3;
  border-top: 4px solid #4caf50;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin: 2rem auto;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-msg {
  color: #dc3545;
  margin-top: 1rem;
}
</style>
