<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from "vue";

import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  config?: Record<string, unknown>;
  resumeOffset?: number;
}

const props = defineProps<Props>();
const emit = defineEmits<{
  trial: [trial: TrialRecord];
  complete: [trials: TrialRecord[]];
  skip: [];
}>();

const resumeOffset = computed(() => Math.max(0, props.resumeOffset ?? 0));

type Phase = "study" | "recognition" | "feedback" | "finished";
const phase = ref<Phase>("study");
const studyFaces = ref<number[]>([]);
const currentTestFace = ref<number | null>(null);
const currentIsNew = ref(false);
const trials = ref<TrialRecord[]>([]);
const totalTrials = ref((props.config?.testTrials as number) ?? 10);
const displayTimer = ref<number | null>(null);
const selectedAnswer = ref<boolean | null>(null);

// Simple deterministic face rendering using emoji + color
const FACE_EMOJIS = ["😊", "😃", "😄", "😁", "🙂", "😎", "🤓", "😇", "🤗", "😋", "😜", "🤪", "😏", "😒", "🙃", "😑", "😶", "🤔", "😐", "😶"];
const FACE_COLORS = ["#FFD700", "#FFA500", "#FF6347", "#ADFF2F", "#00CED1", "#4169E1", "#9370DB", "#FF69B4", "#32CD32", "#20B2AA"];

function generateFaces(count: number): number[] {
  const faces: number[] = [];
  for (let i = 0; i < count; i++) {
    faces.push(i);
  }
  return faces;
}

function getFaceEmoji(idx: number): string {
  return FACE_EMOJIS[idx % FACE_EMOJIS.length];
}

function getFaceColor(idx: number): string {
  return FACE_COLORS[idx % FACE_COLORS.length];
}

function startStudyPhase() {
  studyFaces.value = generateFaces((props.config?.studyCount as number) ?? 4);
  currentTestFace.value = null;
  selectedAnswer.value = null;
  phase.value = "study";
  displayTimer.value = window.setTimeout(() => {
    startRecognition();
  }, (props.config?.studyMs as number) ?? 3000);
}

function startRecognition() {
  const isOld = Math.random() < 0.5;
  currentIsNew.value = !isOld;
  if (isOld) {
    const idx = studyFaces.value[Math.floor(Math.random() * studyFaces.value.length)];
    currentTestFace.value = idx;
  } else {
    let idx: number;
    do {
      idx = Math.floor(Math.random() * 20);
    } while (studyFaces.value.includes(idx));
    currentTestFace.value = idx;
  }
  phase.value = "recognition";
}

function submitAnswer(isSame: boolean) {
  if (phase.value !== "recognition") return;
  clearDisplayTimer();
  const correct = isSame === currentIsNew.value; // user says "same" and it IS new, or user says "different" and it IS old
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: { faceIndex: currentTestFace.value!, isNew: currentIsNew.value },
    response: { claimedNew: isSame },
    correct: (isSame && currentIsNew.value) || (!isSame && !currentIsNew.value),
    reactionMs: 0,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  selectedAnswer.value = trial.correct;
  phase.value = "feedback";
  displayTimer.value = window.setTimeout(() => {
    if (trials.value.length >= totalTrials.value) {
      phase.value = "finished";
      emit("complete", trials.value);
      return;
    }
    startRecognition();
  }, 1200);
}

function clearDisplayTimer() {
  if (displayTimer.value !== null) {
    clearTimeout(displayTimer.value);
    displayTimer.value = null;
  }
}

function skipEarly() {
  clearDisplayTimer();
  if (phase.value === "finished") return;
  phase.value = "finished";
  emit("skip");
}

onBeforeUnmount(clearDisplayTimer);
startStudyPhase();
</script>

<template>
  <div class="face-recognition" data-testid="face-recognition" role="group" aria-label="面孔识别任务">
    <p class="task-progress" data-testid="face-progress">
      第 {{ Math.min(trials.length + 1, totalTrials) }} / {{ totalTrials }} 轮
    </p>

    <section v-if="phase === 'study'" data-testid="face-study">
      <p class="task-instruction">请记住以下 4 张面孔：</p>
      <div class="faces-grid" data-testid="study-faces">
        <div v-for="idx in studyFaces" :key="idx" class="face-card">
          <div class="face-circle" :style="{ backgroundColor: getFaceColor(idx) }">
            {{ getFaceEmoji(idx) }}
          </div>
        </div>
      </div>
      <p class="remember-hint">记住后等待自动进入测试...</p>
    </section>

    <section v-else-if="phase === 'recognition'" data-testid="face-recognition-test">
      <p class="task-instruction">这张面孔是刚才见过的吗？</p>
      <div class="face-card large-face">
        <div class="face-circle" :style="{ backgroundColor: getFaceColor(currentTestFace!) }">
          {{ getFaceEmoji(currentTestFace!) }}
        </div>
      </div>
      <div class="face-buttons">
        <button class="primary-action" data-testid="face-same" type="button" @click="submitAnswer(false)">见过</button>
        <button class="secondary-action" data-testid="face-new" type="button" @click="submitAnswer(true)">没见过</button>
      </div>
    </section>

    <section v-else-if="phase === 'feedback'" data-testid="face-feedback">
      <p :class="['feedback-text', selectedAnswer ? 'correct' : 'incorrect']">
        {{ selectedAnswer ? '✓ 正确' : '✗ 错误' }}
      </p>
    </section>

    <button v-if="phase !== 'finished'" class="secondary-action" data-testid="face-end-early"
            type="button" @click="skipEarly">暂停并返回</button>
  </div>
</template>

<style scoped>
.faces-grid {
  display: flex; gap: 1rem; justify-content: center; margin: 1.5rem 0; flex-wrap: wrap;
}
.face-card { text-align: center; }
.face-circle {
  width: 72px; height: 72px; border-radius: 50%; display: flex;
  align-items: center; justify-content: center; font-size: 2.5rem;
}
.large-face .face-circle { width: 120px; height: 120px; font-size: 4rem; }
.face-buttons { display: flex; gap: 1rem; justify-content: center; margin: 1.5rem 0; }
.remember-hint { text-align: center; color: #888; font-style: italic; }
.feedback-text { font-size: 1.5rem; text-align: center; }
.feedback-text.correct { color: #2f9e44; }
.feedback-text.incorrect { color: #d63636; }
</style>
