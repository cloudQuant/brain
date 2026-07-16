<script setup lang="ts">
import { computed, ref } from "vue";

import {
  generateStroopTrial,
  scoreStroopResponse,
  stroopLabel,
  stroopResponseOptions,
  stroopSymbol,
  type Rng,
  type StroopStimulus,
} from "../../task-runtime/tasks/stroop";
import { createTimer, defaultClock, type Clock } from "../../task-runtime/timing";
import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  config: { trials: number; colorBlindMode?: boolean };
  /** Injectable clock for deterministic tests (NFR-6). */
  clock?: Clock;
  /** Injectable RNG for deterministic stimulus tests (H3). */
  rng?: Rng;
  /** FR-6: trials already submitted to this run before a resume. New trials
   * emit with indices offset+1.. and the task completes after the remainder. */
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
const options = stroopResponseOptions();
const timer = createTimer(clock);
const resumeOffset = computed(() => props.resumeOffset ?? 0);
const remainingTrials = computed(() => Math.max(0, props.config.trials - resumeOffset.value));

const trials = ref<TrialRecord[]>([]);
const stimulus = ref<StroopStimulus>(generateStroopTrial(rng));
const lastCorrect = ref<boolean | null>(null);
const finished = ref(false);

const wordLabel = computed(() => stroopLabel(stimulus.value.wordColorKey));
const inkSymbol = computed(() => stroopSymbol(stimulus.value.inkColorKey));
const inkColor = computed(() => cssColor(stimulus.value.inkColorKey));

function cssColor(key: string): string {
  switch (key) {
    case "red":
      return "#d63636";
    case "green":
      return "#2f9e44";
    case "blue":
      return "#1971c2";
    case "yellow":
      return "#b57a0a";
    default:
      return "#444444";
  }
}

function respond(responseKey: string) {
  if (finished.value) {
    return;
  }
  const reactionMs = Math.round(timer.elapsed());
  const correct = scoreStroopResponse(stimulus.value, responseKey);
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: {
      wordColorKey: stimulus.value.wordColorKey,
      inkColorKey: stimulus.value.inkColorKey,
      isCongruent: stimulus.value.isCongruent,
    },
    response: { responseKey },
    correct,
    reactionMs,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  lastCorrect.value = correct;

  if (trials.value.length >= remainingTrials.value) {
    finished.value = true;
    emit("complete", trials.value);
    return;
  }
  stimulus.value = generateStroopTrial(rng);
  timer.start();
}

function endEarly() {
  if (finished.value) {
    return;
  }
  finished.value = true;
  emit("skip");
}

function handleKeydown(event: KeyboardEvent) {
  const index = Number.parseInt(event.key, 10) - 1;
  if (index >= 0 && index < options.length) {
    respond(options[index]!.key);
  }
}

timer.start();
</script>

<template>
  <div
    class="stroop-task"
    data-testid="stroop-task"
    tabindex="0"
    role="group"
    aria-label="Stroop 颜色文字冲突任务"
    @keydown="handleKeydown"
  >
    <p class="task-instruction" data-testid="stroop-instruction">
      选择文字的<strong>墨水颜色</strong>（而非字义），可按 1-4 键或点击按钮
    </p>
    <p class="task-progress" data-testid="stroop-progress">
      第 {{ Math.min(resumeOffset + trials.length + 1, config.trials) }} / {{ config.trials }} 试次
    </p>

    <div class="stroop-stimulus" data-testid="stroop-stimulus" :style="{ color: inkColor }">
      <span class="stroop-word">{{ wordLabel }}</span>
      <span v-if="config.colorBlindMode" class="stroop-symbol" :aria-label="`墨水颜色符号 ${inkSymbol}`">
        {{ inkSymbol }}
      </span>
    </div>

    <div class="stroop-responses" role="group" aria-label="选择墨水颜色">
      <button
        v-for="(option, index) in options"
        :key="option.key"
        :data-testid="`stroop-response-${option.key}`"
        class="stroop-response"
        type="button"
        :style="{ borderColor: cssColor(option.key) }"
        @click="respond(option.key)"
      >
        <span class="response-symbol" aria-hidden="true">{{ option.symbol }}</span>
        <span class="response-label">{{ option.label }}</span>
        <span class="response-key" aria-hidden="true">{{ index + 1 }}</span>
      </button>
    </div>

    <p
      v-if="lastCorrect !== null"
      class="stroop-feedback"
      :data-testid="`stroop-feedback-${lastCorrect ? 'correct' : 'incorrect'}`"
      :aria-live="'polite'"
    >
      {{ lastCorrect ? "正确" : "再试一次" }}
    </p>

    <button class="secondary-action" data-testid="stroop-end-early" type="button" @click="endEarly">
      暂停并返回
    </button>
  </div>
</template>
