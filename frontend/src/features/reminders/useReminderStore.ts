import { defineStore } from "pinia";
import { ref } from "vue";

import {
  apiReminders,
  type ReminderPreferenceDto,
} from "../../shared/api";

export const useReminderStore = defineStore("reminders", () => {
  const preference = ref<ReminderPreferenceDto | null>(null);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  async function loadPreference() {
    isLoading.value = true;
    error.value = null;
    try {
      preference.value = await apiReminders.getPreference();
    } catch (e) {
      // 404 means no preference yet - that's okay
      preference.value = null;
    } finally {
      isLoading.value = false;
    }
  }

  async function updatePreference(payload: Partial<ReminderPreferenceDto>) {
    isLoading.value = true;
    error.value = null;
    try {
      preference.value = await apiReminders.updatePreference(payload);
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to update reminder";
      throw e;
    } finally {
      isLoading.value = false;
    }
  }

  return { preference, isLoading, error, loadPreference, updatePreference };
});
