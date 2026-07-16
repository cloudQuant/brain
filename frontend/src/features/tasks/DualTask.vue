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

type Phase = "walk" | "count" | "feedback" | "finished";
const phase = ref<Phase>("walk");
const avatarPos = ref(0); // 0-100%
const trials = ref<TrialRecord[]>([]);
const totalTrials = ref((props.config?.trials as number) ?? 10);
const targetDistance = ref(50);
const displayTimer = ref<number | null>(null);
const walkSpeed = ref(0.8);
let animFrame: number | null = null;

function startTrial() {
  if (phase.value === "finished") return;
  avatarPos.value = 0;
  targetDistance.value = 20 + Math.random() * 60;
  const walkMin = (props.config?.walkMin as number) ?? 0.3;
  const walkMax = (props.config?.walkMax as number) ?? 0.8;
  walkSpeed.value = walkMin + Math.random() * (walkMax - walkMin);
  timer.start();
  phase.value = "walk";
  animate();
}

function animate() {
  avatarPos.value += walkSpeed.value;
  if (avatarPos.value >= 100) {
    avatarPos.value = 0;
  }
  animFrame = window.requestAnimationFrame(animate);
}

function handleStep() {
  if (phase.value !== "walk") return;
  if (animFrame !== null) {
    cancelAnimationFrame(animFrame);
    animFrame = null;
  }
  const distance = avatarPos.value;
  const diff = Math.abs(distance - targetDistance.value);
  const reactionMs = Math.round(timer.elapsed());
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: { targetPosition: targetDistance.value },
    response: { actualPosition: distance },
    correct: diff < ((props.config?.targetWindow as number) ?? 10),
    reactionMs,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  phase.value = "feedback";
  displayTimer.value = window.setTimeout(() => {
    if (trials.value.length >= totalTrials.value) {
      phase.value = "finished";
      emit("complete", trials.value);
      return;
    }
    startTrial();
  }, 1000);
}

function clearTimers() {
  if (displayTimer.value !== null) {
    clearTimeout(displayTimer.value);
    displayTimer.value = null;
  }
  if (animFrame !== null) {
    cancelAnimationFrame(animFrame);
    animFrame = null;
  }
}

function skipEarly() {
  clearTimers();
  if (phase.value === "finished") return;
  phase.value = "finished";
  emit("skip");
}

onBeforeUnmount(clearTimers);
startTrial();
</script>

<template>
  <div class="dual-task" data-testid="dual-task" role="group" aria-label="双任务训练">
    <p class="task-progress" data-testid="dual-progress">
      第 {{ Math.min(trials.length + 1, totalTrials) }} / {{ totalTrials }} 轮
    </p>
    <p class="task-instruction">行走的小人会在路径上移动。当他接近目标位置时点击"踏步"按钮！</p>

    <section class="track" data-testid="dual-track">
      <div class="track-line" />
      <div class="target-marker" :style="{ left: targetDistance + '%' }" />
      <div class="avatar" :style="{ left: avatarPos + '%' }" data-testid="dual-avatar">🚶</div>
    </section>

    <button class="primary-action" data-testid="dual-step" type="button" @click="handleStep">
      踏步！
    </button>

    <section v-if="phase === 'feedback'" class="feedback" data-testid="dual-feedback">
      <p>距离目标: {{ Math.abs(avatarPos - targetDistance).toFixed(1) }}%</p>
    </section>

    <button v-if="phase !== 'finished'" class="secondary-action" data-testid="dual-end-early"
            type="button" @click="skipEarly">暂停并返回</button>
  </div>
</template>

<style scoped>
.track {
  position: relative; height: 80px; margin: 1.5rem 0;
  border-bottom: 3px solid #333;
}
.track-line {
  position: absolute; bottom: 0; width: 100%; height: 2px; background: #ccc;
}
.target-marker {
  position: absolute; bottom: -8px; width: 4px; height: 18px;
  background: #d63636; transform: translateX(-2px);
}
.avatar {
  position: absolute; bottom: 5px; font-size: 2rem;
  transition: none;
}
</style>
