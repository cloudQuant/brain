<script setup lang="ts">
import { computed, ref } from "vue";

import {
  buildSchulteGrid,
  isComplete,
  isCorrectClick,
  nextExpected,
} from "../../task-runtime/tasks/schulte";
import { createTimer, defaultClock, type Clock } from "../../task-runtime/timing";
import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  config: { gridSize: number };
  /** Injectable clock for deterministic tests (NFR-6). */
  clock?: Clock;
  /** FR-6: accepted for contract uniformity. Schulte is a single continuous
   * grid, so mid-task resume restarts the grid (grid state is not persisted). */
  resumeOffset?: number;
}
const props = defineProps<Props>();
const emit = defineEmits<{
  trial: [trial: TrialRecord];
  complete: [trials: TrialRecord[]];
  skip: [];
}>();

const clock = props.clock ?? defaultClock;
const timer = createTimer(clock);

const grid = ref<number[]>(buildSchulteGrid(props.config.gridSize));
const trials = ref<TrialRecord[]>([]);
const alreadyCorrect = ref(0);
const errors = ref(0);
const lastWrong = ref(false);
const finished = ref(false);

const CELL_SIZE_PX = 48;
const GRID_GAP_PX = 8;
const target = computed(() => grid.value.length);
const expected = computed(() => nextExpected(alreadyCorrect.value));
const isDone = computed(() => isComplete(alreadyCorrect.value, props.config.gridSize));
const gridStyle = computed(() => ({
  gridTemplateColumns: `repeat(${props.config.gridSize}, minmax(0, 1fr))`,
  maxWidth: `${props.config.gridSize * CELL_SIZE_PX + (props.config.gridSize - 1) * GRID_GAP_PX}px`,
}));

function handleClick(cellIndex: number) {
  if (finished.value) {
    return;
  }
  const reactionMs = Math.round(timer.elapsed());
  const value = grid.value[cellIndex];
  const correct = isCorrectClick(grid.value, cellIndex, alreadyCorrect.value);

  const trial: TrialRecord = {
    trialIndex: trials.value.length + 1,
    stimulus: { cellIndex, value, expected: expected.value },
    response: { clickedValue: value },
    correct,
    reactionMs,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  lastWrong.value = !correct;

  if (correct) {
    alreadyCorrect.value += 1;
    if (isComplete(alreadyCorrect.value, props.config.gridSize)) {
      finished.value = true;
      emit("complete", trials.value);
      return;
    }
  } else {
    errors.value += 1;
  }
  timer.start();
}

function endEarly() {
  if (finished.value) {
    return;
  }
  finished.value = true;
  emit("skip");
}

function isFound(value: number): boolean {
  return value <= alreadyCorrect.value;
}

timer.start();
</script>

<template>
  <div class="schulte-task" data-testid="schulte-task">
    <p class="task-progress" data-testid="schulte-progress">
      已找到 {{ alreadyCorrect }} / {{ target }}，错误 {{ errors }}
    </p>

    <div
      class="schulte-grid"
      :style="gridStyle"
      role="group"
      :aria-label="`Schulte ${config.gridSize} 乘 ${config.gridSize} 表格，请按顺序点击`"
    >
      <button
        v-for="(value, index) in grid"
        :key="value"
        :data-testid="`schulte-cell-${value}`"
        class="schulte-cell"
        :class="{ found: isFound(value) }"
        type="button"
        :disabled="isFound(value)"
        :aria-disabled="isFound(value)"
        @click="handleClick(index)"
      >
        {{ value }}
      </button>
    </div>

    <p
      v-if="lastWrong === true && !isDone"
      class="schulte-feedback"
      data-testid="schulte-feedback-wrong"
      aria-live="polite"
    >
      顺序不对，下一个请找 {{ expected }}
    </p>

    <button class="secondary-action" data-testid="schulte-end-early" type="button" @click="endEarly">
      暂停并返回
    </button>
  </div>
</template>
