import { defineStore } from "pinia";
import { ref } from "vue";

import {
  apiGamification,
  type StreakInfoDto,
  type UserAchievementDto,
} from "../../shared/api";

export const useGamificationStore = defineStore("gamification", () => {
  const streak = ref<StreakInfoDto | null>(null);
  const achievements = ref<UserAchievementDto[]>([]);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  async function loadStreak() {
    isLoading.value = true;
    error.value = null;
    try {
      streak.value = await apiGamification.getStreak();
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to load streak";
    } finally {
      isLoading.value = false;
    }
  }

  async function loadAchievements() {
    isLoading.value = true;
    error.value = null;
    try {
      achievements.value = await apiGamification.listAchievements();
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to load achievements";
    } finally {
      isLoading.value = false;
    }
  }

  async function loadAll() {
    await Promise.all([loadStreak(), loadAchievements()]);
  }

  return { streak, achievements, isLoading, error, loadStreak, loadAchievements, loadAll };
});
