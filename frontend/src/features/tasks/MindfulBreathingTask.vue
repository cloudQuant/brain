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

type BreathPhase = "inhale" | "hold" | "exhale" | "rest";
type TaskPhase = "guided" | "free" | "reflection" | "finished";

const phase = ref<TaskPhase>("guided");
const breathPhase = ref<BreathPhase>("inhale");
const breathTimer = ref<number | null>(null);
const cyclesCompleted = ref(0);
const totalCycles = ref((props.config?.guidedCycles as number) ?? 6);
const trials = ref<TrialRecord[]>([]);
const moodBefore = ref(5);
const moodAfter = ref(5);
const freeBreathTime = ref(0);
const freeTimer = ref<number | null>(null);

const BREATH_TIMINGS: Record<BreathPhase, number> = {
  inhale: 4000,
  hold: 7000,
  exhale: 8000,
  rest: 2000,
};
const PHASE_LABELS: Record<BreathPhase, string> = {
  inhale: "吸气 4 秒",
  hold: "屏息 7 秒",
  exhale: "呼气 8 秒",
  rest: "休息 2 秒",
};

function startGuidedBreathing() {
  let step = 0;
  const steps: BreathPhase[] = ["inhale", "hold", "exhale", "rest"];
  const runStep = () => {
    if (phase.value === "finished") return;
    const bp = steps[step % 4];
    breathPhase.value = bp;
    const duration = BREATH_TIMINGS[bp];
    breathTimer.value = window.setTimeout(() => {
      step++;
      if (step % 4 === 0) {
        cyclesCompleted.value += 1;
        if (cyclesCompleted.value >= totalCycles.value) {
          phase.value = "free";
          startFreeBreathing();
          return;
        }
      }
      runStep();
    }, duration);
  };
  runStep();
}

function startFreeBreathing() {
  freeBreathTime.value = 0;
  freeTimer.value = window.setInterval(() => {
    freeBreathTime.value += 1;
    if (freeBreathTime.value >= ((props.config?.freeSeconds as number) ?? 60)) {
      submitFreeBreathing();
    }
  }, 1000);
}

function submitFreeBreathing() {
  if (freeTimer.value !== null) {
    clearInterval(freeTimer.value);
    freeTimer.value = null;
  }
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: { guidedCycles: cyclesCompleted.value, freeSeconds: freeBreathTime.value },
    response: { moodBefore: moodBefore.value, moodAfter: moodAfter.value },
    correct: true,
    reactionMs: 0,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  phase.value = "reflection";
}

function submitReflection() {
  clearAllTimers();
  if (trials.value.length >= 2) {
    phase.value = "finished";
    emit("complete", trials.value);
    return;
  }
  // Second round: free breathing only
  phase.value = "free";
  startFreeBreathing();
}

function clearAllTimers() {
  if (breathTimer.value !== null) {
    clearTimeout(breathTimer.value);
    breathTimer.value = null;
  }
  if (freeTimer.value !== null) {
    clearInterval(freeTimer.value);
    freeTimer.value = null;
  }
}

function skipEarly() {
  clearAllTimers();
  if (phase.value === "finished") return;
  phase.value = "finished";
  emit("skip");
}

onBeforeUnmount(clearAllTimers);
startGuidedBreathing();
</script>

<template>
  <div class="mindful-breathing" data-testid="mindful-breathing" role="group" aria-label="正念呼吸">
    <p class="task-progress" data-testid="breathing-progress">
      已完成 {{ cyclesCompleted }} / {{ totalCycles }} 轮引导呼吸
    </p>

    <section v-if="phase === 'guided'" data-testid="breathing-guided">
      <p class="task-instruction">跟随引导进行 4-7-8 呼吸法</p>
      <div class="breath-circle-container" data-testid="breath-circle">
        <div class="breath-circle" :class="breathPhase">
          {{ PHASE_LABELS[breathPhase] }}
        </div>
      </div>
    </section>

    <section v-else-if="phase === 'free'" data-testid="breathing-free">
      <p class="task-instruction">自由呼吸，感受气息流动。时间到了会自动进入下一步。</p>
      <p class="timer-display">{{ freeBreathTime }} / {{ (props.config?.freeSeconds as number) ?? 60 }} 秒</p>
      <button class="primary-action" type="button" @click="submitFreeBreathing">我准备好了</button>
    </section>

    <section v-else-if="phase === 'reflection'" data-testid="breathing-reflection">
      <p class="task-instruction">呼吸练习完成了，请评价你的感受变化：</p>
      <p>练习前的心情 (1-10): {{ moodBefore }}</p>
      <input v-model.number="moodAfter" type="range" min="1" max="10" class="mood-slider" />
      <p>练习后的心情 (1-10): {{ moodAfter }}</p>
      <button class="primary-action" data-testid="breathing-submit" type="button" @click="submitReflection">
        提交
      </button>
    </section>

    <button v-if="phase !== 'finished'" class="secondary-action" data-testid="breathing-end-early"
            type="button" @click="skipEarly">暂停并返回</button>
  </div>
</template>

<style scoped>
.breath-circle-container { display: flex; justify-content: center; margin: 2rem 0; }
.breath-circle {
  width: 100px; height: 100px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 0.9rem; font-weight: bold; color: #fff;
  transition: transform 1s ease, background-color 1s ease;
}
.breath-circle.inhale { transform: scale(1.5); background: #2f9e44; }
.breath-circle.hold { transform: scale(1.5); background: #1971c2; }
.breath-circle.exhale { transform: scale(1); background: #d63636; }
.breath-circle.rest { transform: scale(1); background: #888; }
.timer-display { font-size: 2rem; font-weight: bold; text-align: center; }
.mood-slider { width: 200px; margin: 1rem 0; }
</style>
