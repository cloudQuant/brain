import { defineStore } from "pinia";
import { ref } from "vue";

import { apiExperiments } from "../../shared/api";

export const useExperimentStore = defineStore("experiments", () => {
  const flags = ref<Array<{ key: string; enabled: boolean; status: string }>>([]);
  const assignments = ref<Map<string, string>>(new Map());
  const isLoading = ref(false);
  const error = ref<string | null>(null);

  async function loadFlags() {
    isLoading.value = true;
    error.value = null;
    try {
      const result = await apiExperiments.listFlags();
      flags.value = result.map((f) => ({
        key: f.key,
        enabled: f.enabled,
        status: f.status,
      }));
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to load flags";
    } finally {
      isLoading.value = false;
    }
  }

  async function assignVariant(experimentKey: string): Promise<string> {
    try {
      const result = await apiExperiments.assignExperiment(experimentKey);
      assignments.value.set(experimentKey, result.variant);
      return result.variant;
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to assign variant";
      return "control";
    }
  }

  function isFlagEnabled(key: string): boolean {
    const flag = flags.value.find((f) => f.key === key);
    return flag?.enabled ?? false;
  }

  function getVariant(experimentKey: string): string {
    return assignments.value.get(experimentKey) ?? "control";
  }

  return {
    flags,
    assignments,
    isLoading,
    error,
    loadFlags,
    assignVariant,
    isFlagEnabled,
    getVariant,
  };
});
