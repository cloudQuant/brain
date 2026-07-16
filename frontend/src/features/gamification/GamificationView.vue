<script setup lang="ts">
import { onMounted } from "vue";

import { useGamificationStore } from "./useGamificationStore";

const gamification = useGamificationStore();

onMounted(() => {
  gamification.loadAll();
});
</script>

<template>
  <section class="gamification-view" data-testid="gamification-view">
    <h2>🏆 成就与连胜</h2>

    <!-- Streak Card -->
    <div class="streak-card" data-testid="streak-card">
      <h3>🔥 连续训练</h3>
      <div v-if="gamification.streak" class="streak-info">
        <div class="streak-number">
          <span class="value">{{ gamification.streak.current_streak }}</span>
          <span class="label">天</span>
        </div>
        <p>最长连胜：{{ gamification.streak.longest_streak }} 天</p>
        <p v-if="gamification.streak.last_training_date">
          上次训练：{{ gamification.streak.last_training_date }}
        </p>
      </div>
      <p v-else class="loading-text">加载中...</p>
    </div>

    <!-- Achievements Grid -->
    <div class="achievements-section">
      <h3>🎖️ 成就徽章</h3>
      <div v-if="gamification.achievements.length > 0" class="achievements-grid">
        <div
          v-for="achievement in gamification.achievements"
          :key="achievement.id"
          class="achievement-badge"
          :data-testid="`achievement-${achievement.achievement_id}`"
          :title="achievement.achievement_title"
        >
          <span class="badge-icon">{{ achievement.achievement_icon }}</span>
          <span class="badge-title">{{ achievement.achievement_title }}</span>
          <span class="badge-date">{{ achievement.unlocked_at.slice(0, 10) }}</span>
        </div>
      </div>
      <p v-else class="no-achievements">暂无成就徽章，继续训练解锁更多！</p>
    </div>

    <p v-if="gamification.error" class="error-msg" data-testid="gamification-error">{{ gamification.error }}</p>
  </section>
</template>

<style scoped>
.gamification-view {
  max-width: 600px;
  margin: 0 auto;
  padding: 2rem;
}

.streak-card {
  background: linear-gradient(135deg, #ff6b35, #f7931e);
  color: white;
  border-radius: 12px;
  padding: 1.5rem;
  margin-bottom: 1.5rem;
  text-align: center;
}

.streak-number {
  display: flex;
  justify-content: center;
  align-items: baseline;
  gap: 0.25rem;
}

.streak-number .value {
  font-size: 3rem;
  font-weight: 700;
}

.streak-number .label {
  font-size: 1.25rem;
}

.achievements-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
  gap: 1rem;
}

.achievement-badge {
  background-color: #f8f9fa;
  border: 1px solid #dee2e6;
  border-radius: 12px;
  padding: 1rem;
  text-align: center;
  transition: transform 0.2s ease;
}

.achievement-badge:hover {
  transform: translateY(-2px);
}

.badge-icon {
  font-size: 2rem;
  display: block;
  margin-bottom: 0.5rem;
}

.badge-title {
  font-weight: 600;
  font-size: 0.875rem;
  display: block;
  margin-bottom: 0.25rem;
}

.badge-date {
  font-size: 0.75rem;
  color: #6c757d;
}

.loading-text,
.no-achievements {
  color: #6c757d;
  text-align: center;
}

.error-msg {
  color: #dc3545;
  margin-top: 1rem;
  text-align: center;
}
</style>
