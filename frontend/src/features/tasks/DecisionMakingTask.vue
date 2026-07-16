<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from "vue";

import { createTimer, defaultClock } from "../../task-runtime/timing";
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

type Phase = "choice" | "feedback" | "finished";
const phase = ref<Phase>("choice");
const currentScenarioIdx = ref(0);
const trials = ref<TrialRecord[]>([]);
const totalTrials = ref((props.config?.trials as number) ?? 5);
const displayTimer = ref<number | null>(null);
const feedbackExplanation = ref("");

type Scenario = {
  description: string;
  options: Array<{ text: string; utility: number; risk: number }>;
  explanation: string;
};

const SCENARIOS: Scenario[] = [
  {
    description: "你有 1000 元奖金，可以怎么分配？",
    options: [
      { text: "全部存银行", utility: 50, risk: 0 },
      { text: "买稳健理财产品", utility: 70, risk: 20 },
      { text: "投资股票基金", utility: 90, risk: 60 },
      { text: "全部消费掉", utility: 40, risk: 10 },
    ],
    explanation: "稳健理财在风险和收益之间取得了较好的平衡。",
  },
  {
    description: "朋友向你借钱，你打算怎么做？",
    options: [
      { text: "全部借给他", utility: 60, risk: 50 },
      { text: "借一部分，写借条", utility: 80, risk: 15 },
      { text: "拒绝借钱", utility: 40, risk: 30 },
      { text: "借给他但不说条件", utility: 50, risk: 70 },
    ],
    explanation: "部分借款并明确条件既维护关系又降低风险。",
  },
  {
    description: "工作中发现一个可能有问题的方案，你会？",
    options: [
      { text: "直接上报领导", utility: 75, risk: 10 },
      { text: "先自己验证再报告", utility: 85, risk: 5 },
      { text: "假装没看见", utility: 20, risk: 80 },
      { text: "和同事讨论但不报告", utility: 50, risk: 40 },
    ],
    explanation: "先验证再报告是最负责任的做法。",
  },
  {
    description: "网购时发现商品比预期差很多，你会？",
    options: [
      { text: "申请退货退款", utility: 80, risk: 5 },
      { text: "留用但给差评", utility: 60, risk: 20 },
      { text: "自认倒霉不处理", utility: 30, risk: 60 },
      { text: "要求部分退款", utility: 70, risk: 15 },
    ],
    explanation: "退货退款是最保护自己的方式。",
  },
  {
    description: "看到路边有人摔倒，你会怎么做？",
    options: [
      { text: "立刻上前帮忙", utility: 90, risk: 20 },
      { text: "先拍视频再帮忙", utility: 50, risk: 10 },
      { text: "叫其他人来帮忙", utility: 75, risk: 5 },
      { text: "假装没看见走开", utility: 10, risk: 80 },
    ],
    explanation: "直接上前帮助是最佳选择。",
  },
];

const currentScenario = computed(
  () => SCENARIOS[currentScenarioIdx.value % SCENARIOS.length]!,
);

function startRound() {
  if (phase.value === "finished") return;
  if (trials.value.length >= totalTrials.value) {
    phase.value = "finished";
    emit("complete", trials.value);
    return;
  }
  phase.value = "choice";
  timer.start();
}

function makeChoice(optionIndex: number) {
  if (phase.value !== "choice") return;
  clearDisplayTimer();
  const scenario = currentScenario.value;
  const option = scenario.options[optionIndex]!;
  const reactionMs = Math.round(timer.elapsed());
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: { scenario: scenario.description, options: scenario.options.map(o => o.text) },
    response: { chosenIndex: optionIndex, utility: option.utility, risk: option.risk },
    correct: option.utility >= 70 && option.risk <= 25,
    reactionMs,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  feedbackExplanation.value = scenario.explanation;
  currentScenarioIdx.value += 1;
  phase.value = "feedback";
  displayTimer.value = window.setTimeout(() => {
    startRound();
  }, 2000);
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
startRound();
</script>

<template>
  <div class="decision-making" data-testid="decision-making" role="group" aria-label="决策任务">
    <p class="task-progress" data-testid="decision-progress">
      第 {{ Math.min(currentScenarioIdx + 1, totalTrials) }} / {{ totalTrials }} 轮
    </p>

    <section v-if="phase === 'choice'" data-testid="decision-scenario">
      <p class="task-instruction">{{ currentScenario.description }}</p>
      <div class="options-grid" data-testid="decision-options">
        <button
          v-for="(opt, i) in currentScenario.options"
          :key="i"
          class="option-card"
          type="button"
          @click="makeChoice(i)"
        >
          <span class="option-text">{{ opt.text }}</span>
          <div class="option-stats">
            <span>效用: {{ opt.utility }}</span>
            <span>风险: {{ opt.risk }}</span>
          </div>
        </button>
      </div>
    </section>

    <section v-else-if="phase === 'feedback'" data-testid="decision-feedback">
      <p class="feedback-text">选择已记录</p>
      <p>{{ feedbackExplanation }}</p>
    </section>

    <button v-if="phase !== 'finished'" class="secondary-action" data-testid="decision-end-early"
            type="button" @click="skipEarly">暂停并返回</button>
  </div>
</template>

<style scoped>
.option-card {
  display: flex; flex-direction: column; align-items: center; gap: 0.5rem;
  padding: 1rem; margin: 0.5rem; border: 2px solid #ddd; border-radius: 12px;
  cursor: pointer; background: #fff; transition: border-color 0.2s;
}
.option-card:hover { border-color: #1971c2; }
.option-text { font-size: 1.1rem; font-weight: bold; }
.option-stats { display: flex; gap: 1rem; font-size: 0.9rem; color: #666; }
.feedback-text { font-size: 1.3rem; text-align: center; color: #1971c2; }
</style>
