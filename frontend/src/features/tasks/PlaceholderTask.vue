<script setup lang="ts">
import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  /** Accepted for a uniform task-component contract; unused by the placeholder. */
  config?: Record<string, unknown>;
}
defineProps<Props>();
const emit = defineEmits<{
  trial: [trial: TrialRecord];
  complete: [trials: TrialRecord[]];
}>();

function skip() {
  emit("complete", []);
}
</script>

<template>
  <div class="placeholder-task" data-testid="placeholder-task">
    <p class="placeholder-message">
      此任务的交互引擎已就绪，完整玩法将在后续迭代上线。你可以跳过并继续下一个任务。
    </p>
    <button class="primary-action" data-testid="placeholder-complete" type="button" @click="skip">
      完成本任务
    </button>
  </div>
</template>
