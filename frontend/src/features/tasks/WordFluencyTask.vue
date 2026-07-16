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

const CATEGORIES = [
  { name: "水果", words: ["苹果", "香蕉", "橙子", "葡萄", "草莓", "芒果", "桃子", "梨", "西瓜", "樱桃", "柠檬", "蓝莓", "猕猴桃", "菠萝", "椰子", "李子", "杏", "荔枝", "山楂", "番石榴"] },
  { name: "动物", words: ["猫", "狗", "兔子", "老虎", "狮子", "大象", "熊猫", "猴子", "长颈鹿", "斑马", "企鹅", "海豚", "鲸鱼", "老鹰", "鹦鹉", "蝴蝶", "蜜蜂", "乌龟", "鳄鱼", "袋鼠"] },
  { name: "职业", words: ["医生", "教师", "工程师", "律师", "警察", "厨师", "司机", "护士", "画家", "作家", "科学家", "建筑师", "飞行员", "消防员", "农民", "演员", "记者", "会计", "程序员", "设计师"] },
  { name: "颜色", words: ["红色", "蓝色", "绿色", "黄色", "紫色", "橙色", "粉色", "棕色", "黑色", "白色", "灰色", "金色", "银色", "青色", "米色", "咖啡色", "天蓝色", "深红色", "浅绿色", "深紫色"] },
  { name: "食物", words: ["米饭", "面条", "饺子", "包子", "蛋糕", "饼干", "面包", "牛奶", "鸡蛋", "豆腐", "土豆", "番茄", "黄瓜", "萝卜", "玉米", "蘑菇", "洋葱", "辣椒", "花生", "核桃"] },
];

type Phase = "category" | "speaking" | "feedback" | "finished";
const phase = ref<Phase>("category");
const currentCategory = ref(CATEGORIES[0]);
const userWords = ref<string[]>([]);
const trials = ref<TrialRecord[]>([]);
const totalTrials = ref((props.config?.rounds as number) ?? 5);
const timeLeft = ref((props.config?.timeLimit as number) ?? 30);
const timerId = ref<number | null>(null);

function startTrial() {
  if (phase.value === "finished") return;
  userWords.value = [];
  timeLeft.value = (props.config?.timeLimit as number) ?? 30;
  currentCategory.value = CATEGORIES[Math.floor(Math.random() * CATEGORIES.length)];
  phase.value = "speaking";
  timerId.value = window.setInterval(() => {
    timeLeft.value -= 1;
    if (timeLeft.value <= 0) {
      submitWords();
    }
  }, 1000);
}

function addWord() {
  const word = prompt(`请输入"${currentCategory.value.name}"类别的一个词：`);
  if (word && word.trim() && !userWords.value.includes(word.trim())) {
    userWords.value.push(word.trim());
  }
}

function submitWords() {
  if (timerId.value !== null) {
    clearInterval(timerId.value);
    timerId.value = null;
  }
  const trial: TrialRecord = {
    trialIndex: resumeOffset.value + trials.value.length + 1,
    stimulus: { category: currentCategory.value.name, totalTime: 30 },
    response: { words: userWords.value },
    correct: userWords.value.length >= ((props.config?.minWords as number) ?? 3),
    reactionMs: 0,
  };
  trials.value = [...trials.value, trial];
  emit("trial", trial);
  phase.value = "feedback";
  timerId.value = window.setTimeout(() => {
    if (trials.value.length >= totalTrials.value) {
      phase.value = "finished";
      emit("complete", trials.value);
      return;
    }
    startTrial();
  }, 1500);
}

function clearTimers() {
  if (timerId.value !== null) {
    clearInterval(timerId.value);
    clearTimeout(timerId.value);
    timerId.value = null;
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
  <div class="word-fluency" data-testid="word-fluency" role="group" aria-label="词流生成任务">
    <p class="task-progress" data-testid="fluency-progress">
      第 {{ Math.min(trials.length + 1, totalTrials) }} / {{ totalTrials }} 轮
    </p>

    <section v-if="phase === 'speaking'" data-testid="fluency-speaking">
      <p class="task-instruction">请在 {{ (props.config?.timeLimit as number) ?? 30 }} 秒内尽可能多地说出 <strong>{{ currentCategory.name }}</strong> 类别的词</p>
      <p class="timer-display" data-testid="fluency-timer">剩余时间: {{ timeLeft }} 秒</p>
      <p class="word-count">已说: {{ userWords.length }} 个</p>
      <div class="said-words" data-testid="said-words">
        <span v-for="(w, i) in userWords" :key="i" class="word-tag">{{ w }}</span>
      </div>
      <button class="primary-action" type="button" @click="addWord">+ 说一个词</button>
      <button class="secondary-action" type="button" @click="submitWords">提前提交</button>
    </section>

    <section v-else-if="phase === 'feedback'" data-testid="fluency-feedback">
      <p>本词类: {{ currentCategory.name }}</p>
      <p>你说出了 {{ userWords.length }} 个词</p>
      <div class="said-words">
        <span v-for="(w, i) in userWords" :key="i" class="word-tag">{{ w }}</span>
      </div>
    </section>

    <button v-if="phase !== 'finished'" class="secondary-action" data-testid="fluency-end-early"
            type="button" @click="skipEarly">暂停并返回</button>
  </div>
</template>

<style scoped>
.timer-display { font-size: 1.8rem; font-weight: bold; text-align: center; color: #1971c2; }
.word-count { text-align: center; font-size: 1.2rem; }
.word-tag {
  display: inline-block; background: #e8f5e9; border: 1px solid #2f9e44;
  border-radius: 16px; padding: 2px 12px; margin: 4px; font-size: 1rem;
}
.said-words { text-align: center; margin: 1rem 0; }
</style>
