<script setup lang="ts">
import { computed, ref } from "vue";

import {
  buildNBackSequence,
  normalizeNBackConfig,
  type NBackConfig,
  type Rng,
} from "../../task-runtime/tasks/nback";
import { createTimer, defaultClock, type Clock } from "../../task-runtime/timing";
import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  config: NBackConfig;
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
const config = normalizeNBackConfig(props.config);
const timer = createTimer(clock);
const sequence = buildNBackSequence(config, rng);
const trials = ref<TrialRecord[]>([]);
const lastCorrect = ref<boolean | null>(null);
const finished = ref(false);
const resumeOffset = computed(() => Math.max(0, props.resumeOffset ?? 0));
const remainingTrials = computed(() => Math.max(0, config.trials - resumeOffset.value));
const currentIndex = computed(() => resumeOffset.value + trials.value.length);
const currentStimulus = computed(() => sequence[currentIndex.value] ?? sequence[sequence.length - 1]);

function respond(reportedMatch: boolean) {
  if (finished.value || !currentStimulus.value || remainingTrials.value === 0) {
    return;
  }

  const stimulus = currentStimulus.value;
  const reactionMs = Math.round(timer.elapsed());
  const correct = reportedMatch === stimulus.expectedMatch;
  const trial: TrialRecord = {
    trialIndex: currentIndex.value + 1,
    stimulus: {
      position: stimulus.position,
      n: config.n,
      targetType: stimulus.targetType,
      expectedMatch: stimulus.expectedMatch,
    },
    response: { reportedMatch },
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
  if (event.key.toLowerCase() === "y") {
    respond(true);
  }
  if (event.key.toLowerCase() === "n") {
    respond(false);
  }
}

timer.start();
</script>

<template>
  <div
    class="nback-task"
    data-testid="nback-task"
    tabindex="0"
    role="group"
    aria-label="Visual N-Back 位置匹配任务"
    @keydown="handleKeydown"
  >
    <p class="task-instruction">
      判断高亮位置是否与 <strong>{{ config.n }} 个试次前</strong>相同，可按 Y（是）或 N（否）键。
    </p>
    <p class="task-progress" data-testid="nback-progress">
      第 {{ Math.min(currentIndex + 1, config.trials) }} / {{ config.trials }} 试次
    </p>

    <div class="nback-grid" role="img" :aria-label="`高亮位置为第 ${currentStimulus.position + 1} 格`">
      <span
        v-for="cellIndex in 9"
        :key="cellIndex"
        :data-testid="`nback-cell-${cellIndex - 1}`"
        class="nback-cell"
        :class="{ active: cellIndex - 1 === currentStimulus.position }"
        :aria-label="cellIndex - 1 === currentStimulus.position ? `高亮位置，第 ${cellIndex} 格` : `第 ${cellIndex} 格`"
      />
    </div>

    <div class="nback-responses" role="group" aria-label="位置是否匹配">
      <button class="primary-action" data-testid="nback-response-yes" type="button" @click="respond(true)">
        是，相同
      </button>
      <button class="secondary-action" data-testid="nback-response-no" type="button" @click="respond(false)">
        否，不同
      </button>
    </div>

    <p v-if="lastCorrect !== null" class="nback-feedback" :aria-live="'polite'">
      {{ lastCorrect ? "正确" : "再想一想" }}
    </p>

    <button class="secondary-action" data-testid="nback-end-early" type="button" @click="endEarly">
      暂停并返回
    </button>
  </div>
</template>
