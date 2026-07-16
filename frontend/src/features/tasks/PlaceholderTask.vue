<script setup lang="ts">
import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  /** Accepted for a uniform task-component contract; unused by the placeholder. */
  config?: Record<string, unknown>;
  /** FR-6: accepted for contract uniformity; the placeholder has no trials. */
  resumeOffset?: number;
}
defineProps<Props>();
const emit = defineEmits<{
  trial: [trial: TrialRecord];
  complete: [trials: TrialRecord[]];
  skip: [];
}>();

function skip() {
  emit("skip");
}
</script>

<template>
  <div class="placeholder-task" data-testid="placeholder-task">
    <p class="placeholder-message">
      此任务当前不可训练，请返回今日页选择其他项目。
    </p>
    <button class="primary-action" data-testid="placeholder-complete" type="button" @click="skip">
      返回今日
    </button>
  </div>
</template>
