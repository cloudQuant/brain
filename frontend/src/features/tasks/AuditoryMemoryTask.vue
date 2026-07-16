<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from "vue";

import { createTimer, defaultClock, type Clock } from "../../task-runtime/timing";
import {
  buildAuditorySequence,
  createWebAudioToneAdapter,
  type AuditoryMemoryAudioAdapter,
  type AuditoryTone,
  type Rng,
} from "../../task-runtime/tasks/auditory-memory";
import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  config?: Record<string, unknown>;
  resumeOffset?: number;
  clock?: Clock;
  rng?: Rng;
  audioAdapter?: AuditoryMemoryAudioAdapter;
}

const props = defineProps<Props>();
const emit = defineEmits<{
  trial: [trial: TrialRecord];
  complete: [trials: TrialRecord[]];
  skip: [];
}>();

const clock = props.clock ?? defaultClock;
const timer = createTimer(clock);
const rng = props.rng ?? Math.random;
const audioAdapter = props.audioAdapter ?? createWebAudioToneAdapter();
const resumeOffset = computed(() => Math.max(0, props.resumeOffset ?? 0));

type Phase = "ready" | "listening" | "input" | "feedback" | "finished";
const phase = ref<Phase>("ready");
const audioSequence = ref<AuditoryTone[]>([]);
const lastExpectedAnswer = ref<AuditoryTone[]>([]);
const playedToneCount = ref(0);
const userInput = ref("");
const trials = ref<TrialRecord[]>([]);
const currentLength = ref(Math.max(1, (props.config?.startLength as number) ?? 3));
const totalRounds = ref(Math.max(1, (props.config?.maxRounds as number) ?? 6));
const toneMs = computed(() => Math.max(50, (props.config?.toneMs as number) ?? 600));
const toneDurationMs = computed(() => Math.max(80, Math.round(toneMs.value * 0.75)));
const displayTimer = ref<number | null>(null);

function playSequence() {
  if (phase.value === "finished") return;
  clearDisplayTimer();
  audioSequence.value = buildAuditorySequence(currentLength.value, rng);
  userInput.value = "";
  playedToneCount.value = 0;
  phase.value = "listening";
  playNextTone();
}

function playNextTone() {
  displayTimer.value = null;
  if (phase.value !== "listening") return;
  if (playedToneCount.value >= audioSequence.value.length) {
    phase.value = "input";
    timer.start();
    return;
  }

  const tone = audioSequence.value[playedToneCount.value]!;
  audioAdapter.playTone(tone, toneDurationMs.value);
  playedToneCount.value += 1;
  displayTimer.value = window.setTimeout(playNextTone, toneMs.value);
}

function submitInput() {
  if (phase.value !== "input") return;
  clearDisplayTimer();
  const reactionMs = Math.round(timer.elapsed());
  const isForward = trials.value.length % 2 === 0;
  const inputArr = userInput.value.split(",").map(s => s.trim()).filter(Boolean);
  const expected = isForward ? audioSequence.value : [...audioSequence.value].reverse();
  const correct = inputArr.length === expected.length && inputArr.every((v, i) => v === expected[i]);
  lastExpectedAnswer.value = [...expected];
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: { sequence: audioSequence.value, direction: isForward ? "forward" : "backward" },
    response: { input: inputArr.join(",") },
    correct,
    reactionMs,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  phase.value = "feedback";
  displayTimer.value = window.setTimeout(() => {
    displayTimer.value = null;
    if (correct && currentLength.value < 9) {
      currentLength.value += 1;
    } else if (!correct && currentLength.value > ((props.config?.startLength as number) ?? 3)) {
      currentLength.value -= 1;
    }
    if (trials.value.length >= totalRounds.value) {
      phase.value = "finished";
      emit("complete", trials.value);
      return;
    }
    playSequence();
  }, 1500);
}

function clearDisplayTimer() {
  if (displayTimer.value !== null) {
    clearTimeout(displayTimer.value);
    displayTimer.value = null;
  }
}

function skipEarly() {
  if (phase.value === "finished") return;
  clearDisplayTimer();
  audioAdapter.stop();
  phase.value = "finished";
  emit("skip");
}

function cleanup() {
  clearDisplayTimer();
  audioAdapter.stop();
}

onBeforeUnmount(cleanup);
</script>

<template>
  <div class="auditory-memory" data-testid="auditory-memory" role="group" tabindex="0"
       aria-label="听觉工作记忆任务">
    <p class="task-progress" data-testid="audio-progress">
      第 {{ Math.min(trials.length + 1, totalRounds) }} / {{ totalRounds }} 轮
    </p>

    <section v-if="phase === 'ready'" data-testid="audio-ready">
      <p class="task-instruction">准备好后开始播放。每个音符只播放一次。</p>
      <button class="primary-action" data-testid="audio-start" type="button" @click="playSequence">
        开始播放
      </button>
    </section>

    <section v-if="phase === 'listening'" data-testid="audio-listening">
      <p class="task-instruction">请仔细听音阶序列。</p>
      <p class="listening-hint" data-testid="audio-playback-status" role="status" aria-live="polite">
        正在播放第 {{ playedToneCount }} / {{ audioSequence.length }} 个音符
      </p>
    </section>

    <section v-else-if="phase === 'input'" data-testid="audio-input">
      <label class="task-instruction" for="auditory-memory-answer">
        {{ trials.length % 2 === 0 ? '按顺序' : '倒序' }}输入听到的音阶（用逗号分隔）
      </label>
      <input
        id="auditory-memory-answer"
        v-model="userInput"
        class="audio-input"
        data-testid="audio-input"
        type="text"
        autocomplete="off"
        autocapitalize="none"
        spellcheck="false"
        placeholder="如: do, mi, sol"
        @keyup.enter="submitInput"
      />
      <button class="primary-action" data-testid="audio-submit" type="button" @click="submitInput">
        确认
      </button>
    </section>

    <section v-else-if="phase === 'feedback'" data-testid="audio-feedback">
      <p :class="['feedback-text', trials.length > 0 ? (trials[trials.length - 1]?.correct ? 'correct' : 'incorrect') : 'correct']">
        {{ trials.length > 0 && trials[trials.length - 1]?.correct ? '✓ 正确' : '✗ 错误' }}
      </p>
      <p>正确答案: {{ lastExpectedAnswer.join(", ") }}</p>
    </section>

    <button v-if="phase !== 'finished'" class="secondary-action" data-testid="audio-end-early"
            type="button" @click="skipEarly">暂停并返回</button>
  </div>
</template>

<style scoped>
.audio-input {
  font-size: 1.2rem; padding: 0.75rem; margin: 0.5rem 0; width: 250px; text-align: center;
}
.listening-hint { text-align: center; color: #888; font-style: italic; }
.feedback-text { font-size: 1.5rem; text-align: center; }
.feedback-text.correct { color: #2f9e44; }
.feedback-text.incorrect { color: #d63636; }
</style>
