<script setup lang="ts">
import { onBeforeUnmount, ref } from "vue";

import {
  buildDelayedRecallSet,
  isExactRecall,
  normalizeDelayedRecallConfig,
  plannedDelayMs,
  type DelayedRecallConfig,
  type Rng,
} from "../../task-runtime/tasks/delayed-recall";
import { createTimer, defaultClock, type Clock } from "../../task-runtime/timing";
import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  config: DelayedRecallConfig;
  /** Injectable clock for deterministic reaction-time tests (NFR-6). */
  clock?: Clock;
  /** Injectable random source for deterministic study-word tests. */
  rng?: Rng;
  /** Accepted for the uniform task contract; this task records one recall trial. */
  resumeOffset?: number;
}

type Phase = "study" | "waiting" | "recall" | "finished";

const props = defineProps<Props>();
const emit = defineEmits<{
  trial: [trial: TrialRecord];
  complete: [trials: TrialRecord[]];
  skip: [];
}>();

const clock = props.clock ?? defaultClock;
const rng = props.rng ?? Math.random;
const config = normalizeDelayedRecallConfig(props.config);
const memorySet = buildDelayedRecallSet(config.items, rng);
const timer = createTimer(clock);
const phase = ref<Phase>("study");
const selectedWords = ref<string[]>([]);
const trials = ref<TrialRecord[]>([]);
const delayStartedAt = ref<number | null>(null);
const actualDelayMs = ref(0);
let delayTimer: number | undefined;

function startDelay() {
  if (phase.value !== "study") {
    return;
  }
  phase.value = "waiting";
  delayStartedAt.value = clock();
  delayTimer = window.setTimeout(beginRecall, plannedDelayMs(config.delayMinutes));
}

function beginRecall() {
  if (phase.value !== "waiting") {
    return;
  }
  clearDelayTimer();
  actualDelayMs.value = Math.max(0, Math.round(clock() - (delayStartedAt.value ?? clock())));
  phase.value = "recall";
  timer.start();
}

function toggleWord(word: string) {
  if (phase.value !== "recall") {
    return;
  }
  selectedWords.value = selectedWords.value.includes(word)
    ? selectedWords.value.filter((item) => item !== word)
    : [...selectedWords.value, word];
}

function submitRecall() {
  if (phase.value !== "recall") {
    return;
  }
  const recalledWords = [...selectedWords.value];
  const trial: TrialRecord = {
    trialIndex: Math.max(0, props.resumeOffset ?? 0) + 1,
    stimulus: {
      studyWords: memorySet.targets,
      plannedDelayMinutes: config.delayMinutes,
      actualDelayMs: actualDelayMs.value,
    },
    response: { recalledWords },
    correct: isExactRecall(memorySet.targets, recalledWords),
    reactionMs: Math.round(timer.elapsed()),
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  phase.value = "finished";
  emit("complete", trials.value);
}

function endEarly() {
  if (phase.value === "finished") {
    return;
  }
  clearDelayTimer();
  phase.value = "finished";
  emit("skip");
}

function clearDelayTimer() {
  if (delayTimer !== undefined) {
    window.clearTimeout(delayTimer);
    delayTimer = undefined;
  }
}

onBeforeUnmount(clearDelayTimer);
</script>

<template>
  <div class="delayed-recall-task" data-testid="delayed-recall-task">
    <section v-if="phase === 'study'" data-testid="delayed-recall-study">
      <p class="task-instruction">
        请记住以下 {{ config.items }} 个词。确认记住后，开始 {{ config.delayMinutes }} 分钟的延迟计时。
      </p>
      <div class="delayed-recall-study-words" aria-label="需要记住的词语">
        <span
          v-for="(word, index) in memorySet.targets"
          :key="word"
          :data-testid="`delayed-recall-study-word-${index}`"
          class="delayed-recall-word"
        >
          {{ word }}
        </span>
      </div>
      <button class="primary-action" data-testid="delayed-recall-start-delay" type="button" @click="startDelay">
        我已记住，开始等待
      </button>
    </section>

    <section v-else-if="phase === 'waiting'" data-testid="delayed-recall-waiting">
      <p class="task-instruction">
        延迟计时中。计时结束后会自动进入回忆；也可以在准备好时立即回忆，实际等待时长会被如实记录。
      </p>
      <button class="primary-action" data-testid="delayed-recall-begin-recall" type="button" @click="beginRecall">
        现在开始回忆
      </button>
    </section>

    <section v-else-if="phase === 'recall'" data-testid="delayed-recall-options">
      <p class="task-instruction">选出刚才学习过的所有词语，再提交答案。</p>
      <div class="delayed-recall-options" role="group" aria-label="选择记住的词语">
        <button
          v-for="word in memorySet.options"
          :key="word"
          :data-testid="memorySet.targets.includes(word) ? 'delayed-recall-target-option' : 'delayed-recall-lure-option'"
          class="delayed-recall-option"
          :class="{ selected: selectedWords.includes(word) }"
          :aria-pressed="selectedWords.includes(word)"
          type="button"
          @click="toggleWord(word)"
        >
          {{ word }}
        </button>
      </div>
      <button class="primary-action" data-testid="delayed-recall-submit" type="button" @click="submitRecall">
        提交回忆
      </button>
    </section>

    <button
      v-if="phase !== 'finished'"
      class="secondary-action"
      data-testid="delayed-recall-end-early"
      type="button"
      @click="endEarly"
    >
      暂停并返回
    </button>
  </div>
</template>
