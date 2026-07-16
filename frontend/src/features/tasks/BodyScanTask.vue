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

const allBodyParts = [
  "脚趾", "脚掌", "脚踝", "小腿", "膝盖", "大腿", "臀部",
  "腰部", "腹部", "胸部", "背部", "肩膀", "手臂", "手腕",
  "手指", "颈部", "肩膀", "面部", "头部顶部",
];
const requestedParts = (props.config?.partsCount as number) ?? 19;
const bodyParts = allBodyParts.slice(0, Math.max(1, Math.min(allBodyParts.length, requestedParts)));

const trials = ref<TrialRecord[]>([]);
const scansCompleted = ref(0);
const totalScans = ref(Math.max(1, (props.config?.scanRounds as number) ?? 1));
const currentBodyPart = ref(0);
const bodyFocus = ref("");
const phase = ref<"instruction" | "scanning" | "reflection" | "finished">("instruction");
const displayTimer = ref<number | null>(null);
const scanDurationMs = Math.max(1, (props.config?.secondsPerPart as number) ?? 15) * 1000;

function startScan() {
  if (phase.value !== "instruction") return;
  scansCompleted.value = 0;
  currentBodyPart.value = 0;
  bodyFocus.value = bodyParts[0]!;
  phase.value = "scanning";
  scheduleNextPart();
}

function scheduleNextPart() {
  clearDisplayTimer();
  displayTimer.value = window.setTimeout(advanceScan, scanDurationMs);
}

function advanceScan() {
  displayTimer.value = null;
  if (phase.value !== "scanning") return;

  if (currentBodyPart.value + 1 < bodyParts.length) {
    currentBodyPart.value += 1;
    bodyFocus.value = bodyParts[currentBodyPart.value]!;
    scheduleNextPart();
    return;
  }

  scansCompleted.value += 1;
  if (scansCompleted.value < totalScans.value) {
    currentBodyPart.value = 0;
    bodyFocus.value = bodyParts[0]!;
    scheduleNextPart();
    return;
  }

  phase.value = "reflection";
}

function completeReflection() {
  if (phase.value !== "reflection") return;
  clearDisplayTimer();
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: { bodyPartsScanned: bodyParts.length, scansCompleted: scansCompleted.value },
    response: { focusArea: bodyFocus.value },
    correct: true,
    reactionMs: 0,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  phase.value = "finished";
  emit("complete", trials.value);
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
</script>

<template>
  <div class="body-scan" data-testid="body-scan" role="group" aria-label="身体扫描">
    <p class="task-progress" data-testid="scan-progress">
      扫描 {{ Math.min(scansCompleted + 1, totalScans) }} / {{ totalScans }} 轮
    </p>

    <section v-if="phase === 'instruction'" data-testid="scan-instruction">
      <p class="task-instruction">身体扫描将带你逐步关注身体的每一个部位。准备好了吗？</p>
      <button class="primary-action" data-testid="scan-start" type="button" @click="startScan">
        开始扫描
      </button>
    </section>

    <section v-else-if="phase === 'scanning'" data-testid="scan-scanning" aria-live="polite">
      <p class="task-instruction">请将注意力集中在：<strong>{{ bodyFocus }}</strong></p>
      <p class="scan-counter">
        当前部位: {{ currentBodyPart + 1 }} / {{ bodyParts.length }}
      </p>
      <div class="scan-bar" data-testid="scan-bar">
        <div class="scan-fill" :style="{ width: `${(currentBodyPart / bodyParts.length) * 100}%` }" />
      </div>
      <p class="scan-tip">感受这个部位的温度、紧张感和感觉...</p>
    </section>

    <section v-else-if="phase === 'reflection'" data-testid="scan-reflection" aria-live="polite">
      <p>扫描完成！你关注了 {{ bodyParts.length }} 个身体部位。</p>
      <p>整体感受如何？</p>
      <button class="primary-action" data-testid="scan-complete" type="button" @click="completeReflection">
        完成
      </button>
    </section>

    <button v-if="phase !== 'finished'" class="secondary-action" data-testid="scan-end-early"
            type="button" @click="skipEarly">暂停并返回</button>
  </div>
</template>

<style scoped>
.scan-bar {
  width: 100%; height: 12px; background: #e0e0e0; border-radius: 6px;
  margin: 1.5rem 0; overflow: hidden;
}
.scan-fill {
  height: 100%; background: linear-gradient(90deg, #2f9e44, #8bc34a);
  transition: width 0.5s ease;
}
.scan-counter { font-size: 1.2rem; text-align: center; color: #666; }
.scan-tip { text-align: center; font-style: italic; color: #888; }
</style>
