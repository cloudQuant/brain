import { defineStore } from "pinia";
import { ref } from "vue";

import type { TrialRecord } from "../../task-runtime/types";

export const useMindfulnessStore = defineStore("mindfulness", () => {
  const phase = ref<"idle" | "breathing" | "body-scan" | "complete">("idle");
  const breathCycle = ref(0);
  const totalBreaths = ref(0);
  const focusScore = ref(0);
  const trials = ref<TrialRecord[]>([]);
  const isLoading = ref(false);

  function startBreathingSession() {
    phase.value = "breathing";
    breathCycle.value = 0;
    totalBreaths.value = 0;
    focusScore.value = 0;
  }

  function startBodyScanSession() {
    phase.value = "body-scan";
  }

  function incrementBreathCycle() {
    breathCycle.value += 1;
    totalBreaths.value += 1;
  }

  function recordFocusEvent(isFocused: boolean) {
    focusScore.value += isFocused ? 1 : -1;
  }

  function completeSession() {
    phase.value = "complete";
  }

  function reset() {
    phase.value = "idle";
    breathCycle.value = 0;
    totalBreaths.value = 0;
    focusScore.value = 0;
  }

  return {
    phase,
    breathCycle,
    totalBreaths,
    focusScore,
    isLoading,
    startBreathingSession,
    startBodyScanSession,
    incrementBreathCycle,
    recordFocusEvent,
    completeSession,
    reset,
  };
});
