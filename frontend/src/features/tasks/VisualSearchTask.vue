<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from "vue";

import {
  buildVisualSearchTrial,
  normalizeVisualSearchConfig,
  type Rng,
  type VisualSearchConfig,
  type VisualSearchStimulus,
} from "../../task-runtime/tasks/visual-search";
import { createTimer, defaultClock, type Clock } from "../../task-runtime/timing";
import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  config: VisualSearchConfig;
  /** Injectable clock for deterministic reaction-time tests (NFR-6). */
  clock?: Clock;
  /** Injectable random source for deterministic stimulus tests. */
  rng?: Rng;
  /** Trials already submitted before an authenticated-session resume. */
  resumeOffset?: number;
}

const props = defineProps<Props>();
const emit = defineEmits<{
  trial: [trial: TrialRecord];
  complete: [trials: TrialRecord[]];
  skip: [];
}>();

const clock = props.clock ?? defaultClock;
const rng = props.rng ?? Math.random;
const config = normalizeVisualSearchConfig(props.config);
const timer = createTimer(clock);
const trials = ref<TrialRecord[]>([]);
const currentStimulus = ref<VisualSearchStimulus>(buildVisualSearchTrial(config.distractors, rng));
const active = ref(false);
const finished = ref(false);
const lastCorrect = ref<boolean | null>(null);
const resumeOffset = computed(() => Math.max(0, props.resumeOffset ?? 0));
const remainingTrials = computed(() => Math.max(0, config.trials - resumeOffset.value));
const currentNumber = computed(() => resumeOffset.value + trials.value.length + 1);
let deadline: number | undefined;

function startTrial() {
  if (active.value || finished.value || remainingTrials.value === 0) {
    return;
  }
  active.value = true;
  lastCorrect.value = null;
  timer.start();
  deadline = window.setTimeout(() => recordResponse(undefined), config.displayMs);
}

function recordResponse(clickedIndex: number | undefined) {
  if (!active.value || finished.value) {
    return;
  }
  clearDeadline();
  active.value = false;

  const timedOut = clickedIndex === undefined;
  const correct = !timedOut && clickedIndex === currentStimulus.value.targetIndex;
  const trial: TrialRecord = {
    trialIndex: currentNumber.value,
    stimulus: {
      targetSymbol: currentStimulus.value.targetSymbol,
      targetIndex: currentStimulus.value.targetIndex,
      distractorCount: config.distractors,
      displayMs: config.displayMs,
    },
    response: timedOut ? { timedOut: true } : { clickedIndex, timedOut: false },
    correct,
    reactionMs: timedOut ? config.displayMs : Math.round(timer.elapsed()),
  };

  trials.value = [...trials.value, trial];
  emit("trial", trial);
  lastCorrect.value = correct;

  if (trials.value.length >= remainingTrials.value) {
    finished.value = true;
    emit("complete", trials.value);
    return;
  }
  currentStimulus.value = buildVisualSearchTrial(config.distractors, rng);
}

function clearDeadline() {
  if (deadline !== undefined) {
    window.clearTimeout(deadline);
    deadline = undefined;
  }
}

function endEarly() {
  if (finished.value) {
    return;
  }
  clearDeadline();
  active.value = false;
  finished.value = true;
  emit("skip");
}

function handleKeydown(event: KeyboardEvent) {
  const index = Number.parseInt(event.key, 10) - 1;
  if (index >= 0 && index < currentStimulus.value.cells.length) {
    recordResponse(index);
  }
}

onBeforeUnmount(clearDeadline);
</script>

<template>
  <div
    class="visual-search-task"
    data-testid="visual-search-task"
    tabindex="0"
    role="group"
    aria-label="Visual Search 目标查找任务"
    @keydown="handleKeydown"
  >
    <p class="task-instruction">
      找到并点击 <strong>{{ currentStimulus.targetSymbol }}</strong>。每轮展示 {{ config.displayMs }} 毫秒，可按数字键选择格子。
    </p>
    <p class="task-progress" data-testid="visual-search-progress">
      第 {{ Math.min(currentNumber, config.trials) }} / {{ config.trials }} 试次
    </p>

    <button
      v-if="!active && !finished"
      class="primary-action"
      data-testid="visual-search-start"
      type="button"
      @click="startTrial"
    >
      显示图形
    </button>

    <div
      v-if="active"
      class="visual-search-grid"
      role="group"
      :aria-label="`从 ${currentStimulus.cells.length} 个图形中找到 ${currentStimulus.targetSymbol}`"
    >
      <button
        v-for="(symbol, index) in currentStimulus.cells"
        :key="index"
        :data-testid="index === currentStimulus.targetIndex ? 'visual-search-target' : `visual-search-cell-${index}`"
        class="visual-search-cell"
        type="button"
        :aria-label="`第 ${index + 1} 格`"
        @click="recordResponse(index)"
      >
        {{ symbol }}
      </button>
    </div>

    <p v-if="lastCorrect !== null" class="visual-search-feedback" :aria-live="'polite'">
      {{ lastCorrect ? "找到了" : "本轮未找到目标" }}
    </p>

    <button class="secondary-action" data-testid="visual-search-end-early" type="button" @click="endEarly">
      暂停并返回
    </button>
  </div>
</template>
