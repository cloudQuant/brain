import { defineStore } from "pinia";
import { ref } from "vue";

import {
  apiWellbeing,
  type MoodEntryDto,
  type MoodHistoryDto,
} from "../../shared/api";

export const useWellbeingStore = defineStore("wellbeing", () => {
  const moodHistory = ref<MoodHistoryDto | null>(null);
  const latestEntry = ref<MoodEntryDto | null>(null);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  async function logMood(payload: {
    mood_score?: number;
    energy_level?: number;
    stress_level?: number;
    sleep_hours?: number | null;
    sleep_quality?: number | null;
    tags?: string[];
    note?: string | null;
  }) {
    isLoading.value = true;
    error.value = null;
    try {
      latestEntry.value = await apiWellbeing.logMood(payload);
      // Reload history to reflect the new entry
      await loadHistory();
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to log mood";
      throw e;
    } finally {
      isLoading.value = false;
    }
  }

  async function loadHistory(days = 30) {
    isLoading.value = true;
    error.value = null;
    try {
      moodHistory.value = await apiWellbeing.getMoodHistory(days);
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to load mood history";
    } finally {
      isLoading.value = false;
    }
  }

  return {
    moodHistory,
    latestEntry,
    isLoading,
    error,
    logMood,
    loadHistory,
  };
});
