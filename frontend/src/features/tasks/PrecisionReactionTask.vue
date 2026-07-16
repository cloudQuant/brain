<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from "vue";

import { createTimer, defaultClock, type Clock } from "../../task-runtime/timing";
import type { TrialRecord } from "../../task-runtime/types";

interface Props {
  config?: Record<string, unknown>;
  resumeOffset?: number;
  clock?: Clock;
}

const props = defineProps<Props>();
const emit = defineEmits<{
  trial: [trial: TrialRecord];
  complete: [trials: TrialRecord[]];
  skip: [];
}>();

const clock = props.clock ?? defaultClock;
const timer = createTimer(clock);
const resumeOffset = computed(() => Math.max(0, props.resumeOffset ?? 0));

type Phase = "waiting" | "go" | "respond" | "feedback" | "finished";
const phase = ref<Phase>("waiting");
const goDelay = ref(0);
const reactionTime = ref(0);
const trials = ref<TrialRecord[]>([]);
const totalTrials = ref((props.config?.trials as number) ?? 15);
const displayTimer = ref<number | null>(null);
const targetTime = ref((props.config?.targetMs as number) ?? 1000);

function startTrial() {
  if (phase.value === "finished") return;
  phase.value = "waiting";
  timer.reset();
  const delay = 1500 + Math.random() * 2500;
  goDelay.value = delay;
  displayTimer.value = window.setTimeout(() => {
    displayTimer.value = null;
    phase.value = "go";
    timer.start();
  }, delay);
}

function handlePress() {
  if (phase.value !== "go") return;
  clearDisplayTimer();
  const rt = Math.round(timer.elapsed());
  reactionTime.value = rt;
  const accuracy = 1 - Math.abs(rt - targetTime.value) / targetTime.value;
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: { targetMs: targetTime.value, preStimulusDelayMs: goDelay.value },
    response: { pressedAt: rt },
    correct: accuracy > 0.5,
    reactionMs: rt,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  phase.value = "feedback";
  displayTimer.value = window.setTimeout(() => {
    displayTimer.value = null;
    if (trials.value.length >= totalTrials.value) {
      phase.value = "finished";
      emit("complete", trials.value);
      return;
    }
    startTrial();
  }, 800);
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
startTrial();
</script>

<template>
  <div class="precision-reaction-task" data-testid="precision-reaction-task" role="group"
       aria-label="精确反应时任务">
    <p class="task-progress" data-testid="precision-progress">
      第 {{ Math.min(trials.length + 1, totalTrials) }} / {{ totalTrials }} 轮
    </p>
    <p class="task-instruction">当绿色方块出现后，请在刚好 {{ targetTime }} 毫秒时点击按钮。</p>

    <section v-if="phase === 'waiting'" class="wait-phase" data-testid="precision-waiting">
      <div class="square-wait" />
      <p>等待...</p>
    </section>

    <section v-else-if="phase === 'go'" class="go-phase" data-testid="precision-go">
      <button
        class="square-go"
        data-testid="precision-target"
        type="button"
        aria-label="绿色目标，立即按下"
        @mousedown="handlePress"
        @touchstart.prevent="handlePress"
        @keydown.enter.prevent="handlePress"
        @keydown.space.prevent="handlePress"
      />
      <p>现在点击！</p>
    </section>

    <section v-else-if="phase === 'feedback'" class="feedback-phase" data-testid="precision-feedback"
             aria-live="polite">
      <p class="rt-result">{{ reactionTime }} ms</p>
      <p :class="['accuracy-label', Math.abs(reactionTime - targetTime) <= ((props.config?.windowMs as number) ?? 300) ? 'good' : 'bad']">
        {{ Math.abs(reactionTime - targetTime) <= ((props.config?.windowMs as number) ?? 300) ? '精准！' : '偏差较大' }}
      </p>
    </section>

    <button v-if="phase !== 'finished'" class="secondary-action" data-testid="precision-end-early"
            type="button" @click="skipEarly">暂停并返回</button>
  </div>
</template>

<style scoped>
.square-wait {
  width: 120px; height: 120px; background: #d63636; border-radius: 12px;
  margin: 2rem auto;
}
.square-go {
  width: 120px; height: 120px; background: #2f9e44; border-radius: 12px;
  margin: 2rem auto; cursor: pointer; border: 0; display: block;
}
.rt-result { font-size: 2rem; font-weight: bold; text-align: center; }
.accuracy-label { text-align: center; font-size: 1.2rem; }
.accuracy-label.good { color: #2f9e44; }
.accuracy-label.bad { color: #d63636; }
</style>
