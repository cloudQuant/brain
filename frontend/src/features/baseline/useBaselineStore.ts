import { defineStore } from "pinia";
import { ref } from "vue";

import { apiBaseline, type BaselineProfileDto, type BaselineTaskResultDto } from "../../shared/api";

export const useBaselineStore = defineStore("baseline", () => {
  const profile = ref<BaselineProfileDto | null>(null);
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  async function loadProfile() {
    isLoading.value = true;
    error.value = null;
    try {
      profile.value = await apiBaseline.getProfile();
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to load baseline";
      profile.value = null;
    } finally {
      isLoading.value = false;
    }
  }

  async function submitResults(
    results: Omit<BaselineTaskResultDto, "completed">[],
    selfReport: Record<string, unknown> = {},
  ) {
    isLoading.value = true;
    error.value = null;
    try {
      const fullResults: BaselineTaskResultDto[] = results.map((r) => ({
        ...r,
        completed: true,
      }));
      profile.value = await apiBaseline.submitResults(fullResults, selfReport);
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to submit baseline";
      throw e;
    } finally {
      isLoading.value = false;
    }
  }

  return { profile, isLoading, error, loadProfile, submitResults };
});
