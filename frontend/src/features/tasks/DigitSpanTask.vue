<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from "vue";

import { createTimer, defaultClock, type Clock } from "../../task-runtime/timing";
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

const clock = defaultClock;
const timer = createTimer(clock);
const resumeOffset = computed(() => Math.max(0, props.resumeOffset ?? 0));

type Phase = "encoding" | "input" | "feedback" | "finished";
const phase = ref<Phase>("encoding");
const sequence = ref<string>("");
const userInput = ref("");
const trials = ref<TrialRecord[]>([]);
const currentLength = ref((props.config?.startLength as number) ?? 3);
const roundCorrect = ref(false);
const streakCorrect = ref(0);
const totalRounds = ref((props.config?.maxRounds as number) ?? 3);
const maxPossibleLength = ref(3);
const displayTimer = ref<number | null>(null);

const progressLabel = computed(() => {
  const completed = resumeOffset.value;
  return `第 ${Math.min(completed + 1, totalRounds.value)} / ${totalRounds.value} 轮`;
});

function generateSequence(length: number): string {
  let s = "";
  for (let i = 0; i < length; i++) {
    s += Math.floor(Math.random() * 10).toString();
  }
  return s;
}

function startRound() {
  if (phase.value === "finished") return;
  sequence.value = generateSequence(currentLength.value);
  userInput.value = "";
  timer.start();
  phase.value = "encoding";

  const encodingMs = (props.config?.encodingMs as number) ?? 2500;
  const displayMs = Math.max(1500, encodingMs - (currentLength.value - 3) * 200);
  displayTimer.value = window.setTimeout(() => {
    phase.value = "input";
  }, displayMs);
}

function submitInput() {
  if (phase.value !== "input" || !sequence.value) return;
  clearDisplayTimer();
  const reactionMs = Math.round(timer.elapsed());
  const isForward = streakCorrect.value % 2 === 0;
  const correct = isForward
    ? userInput.value === sequence.value
    : userInput.value === sequence.value.split("").reverse().join("");
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: { sequence: sequence.value, direction: isForward ? "forward" : "backward", length: currentLength.value },
    response: { userInput: userInput.value },
    correct,
    reactionMs,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  roundCorrect.value = correct;
  if (correct) {
    streakCorrect.value += 1;
    maxPossibleLength.value = Math.max(maxPossibleLength.value, currentLength.value + 1);
  } else {
    streakCorrect.value = 0;
  }
  phase.value = "feedback";
  displayTimer.value = window.setTimeout(() => {
    if (streakCorrect.value >= 2) {
      currentLength.value = Math.min(currentLength.value + 1, 9);
      streakCorrect.value = 0;
    }
    if (trials.value.length >= totalRounds.value) {
      phase.value = "finished";
      emit("complete", trials.value);
      return;
    }
    startRound();
  }, 1200);
}

function skipRound() {
  clearDisplayTimer();
  if (phase.value === "finished") return;
  phase.value = "finished";
  emit("skip");
}

function clearDisplayTimer() {
  if (displayTimer.value !== null) {
    clearTimeout(displayTimer.value);
    displayTimer.value = null;
  }
}

onBeforeUnmount(clearDisplayTimer);

startRound();
</script>

<template>
  <div class="digit-span-task" data-testid="digit-span-task" tabindex="0" role="group"
       aria-label="数字跨度工作记忆任务">
    <p class="task-progress" data-testid="digit-span-progress">{{ progressLabel }}</p>

    <section v-if="phase === 'encoding'" data-testid="digit-span-encoding">
      <p class="task-instruction">请牢记以下数字：</p>
      <p class="digit-display" data-testid="digit-sequence">{{ sequence }}</p>
    </section>

    <section v-else-if="phase === 'input'" data-testid="digit-span-input">
      <p class="task-instruction">
        {{ streakCorrect % 2 === 0 ? '请按顺序' : '请倒序' }}输入刚才看到的数字
      </p>
      <input
        v-model="userInput"
        class="digit-input"
        data-testid="digit-input"
        type="text"
        inputmode="numeric"
        maxlength="9"
        placeholder="在此输入数字"
        @keyup.enter="submitInput"
      />
      <button class="primary-action" data-testid="digit-submit" type="button" @click="submitInput">
        确认
      </button>
    </section>

    <section v-else-if="phase === 'feedback'" data-testid="digit-span-feedback">
      <p :class="['feedback-text', roundCorrect ? 'correct' : 'incorrect']">
        {{ roundCorrect ? '✓ 正确' : '✗ 错误' }}
      </p>
      <p v-if="!roundCorrect" class="digit-display" data-testid="correct-answer">正确答案: {{ sequence }}</p>
    </section>

    <button v-if="phase !== 'finished'" class="secondary-action" data-testid="digit-end-early"
            type="button" @click="skipRound">暂停并返回</button>
  </div>
</template>

<style scoped>
.digit-display {
  font-size: 2.5rem;
  font-weight: bold;
  letter-spacing: 0.5rem;
  text-align: center;
  padding: 2rem;
  margin: 1rem 0;
}
.digit-input {
  font-size: 1.5rem;
  padding: 0.75rem;
  margin: 0.5rem 0;
  width: 200px;
  text-align: center;
  letter-spacing: 0.3rem;
}
.feedback-text { font-size: 1.5rem; text-align: center; }
.feedback-text.correct { color: #2f9e44; }
.feedback-text.incorrect { color: #d63636; }
</style>
