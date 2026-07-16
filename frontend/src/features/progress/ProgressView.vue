<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { apiProgress, type ProgressCalendarDto } from "../../shared/api";
import { domainLabels } from "../../shared/domainLabels";
import { useApiSession } from "../../shared/useApiSession";
import { useAuthStore } from "../../shared/useAuthStore";
import { useTrainingStore } from "../../shared/useTrainingStore";
import { taskBySlug, taskRegistry } from "../../task-runtime/registry";
import type { CognitiveDomain } from "../../task-runtime/types";
import MonthlyTrainingCalendar from "./MonthlyTrainingCalendar.vue";
import {
  addMonths,
  aggregateGuestCalendarDays,
  currentMonthKey,
  type CalendarDayDto,
} from "./calendar";

const auth = useAuthStore();
const store = useTrainingStore();
const apiSession = useApiSession();
const MIN_DOMAIN_TREND_TRIALS = 5;
const registryDomains = [...new Set(taskRegistry.map((task) => task.domain))];

const isUsingApi = computed(() => auth.isAuthenticated);

const localLiteScore = computed(() => 50 + store.completedSessions * 3 + store.progressPercent * 0.2);

const liteScore = computed(() =>
  isUsingApi.value ? apiSession.progress.value?.brain_health_lite.score ?? 0 : Math.round(localLiteScore.value),
);
const completedSessions = computed(() =>
  isUsingApi.value ? apiSession.progress.value?.completed_sessions ?? 0 : store.completedSessions,
);

const calendarMonth = ref(currentMonthKey());
const calendarResponse = ref<ProgressCalendarDto | null>(null);
const calendarLoading = ref(false);
const calendarError = ref(false);
let calendarRequestId = 0;

const calendarDays = computed<CalendarDayDto[]>(() => {
  if (isUsingApi.value) {
    return calendarResponse.value?.days ?? [];
  }
  return aggregateGuestCalendarDays(store.taskScoreHistory, calendarMonth.value);
});

function isCurrentCalendarRequest(
  requestId: number,
  token: string | null,
  userId: string | null,
  month: string,
): boolean {
  return (
    requestId === calendarRequestId &&
    auth.token === token &&
    (auth.user?.id ?? null) === userId &&
    calendarMonth.value === month
  );
}

async function loadCalendar(
  token: string | null,
  userId: string | null,
  requestedMonth: string,
) {
  const requestId = ++calendarRequestId;
  if (token === null) {
    calendarResponse.value = null;
    calendarError.value = false;
    calendarLoading.value = false;
    return;
  }

  calendarLoading.value = true;
  calendarError.value = false;
  try {
    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    const utcOffsetMinutes = -new Date().getTimezoneOffset();
    const response = await apiProgress.getCalendar(requestedMonth, timezone, utcOffsetMinutes);
    if (isCurrentCalendarRequest(requestId, token, userId, requestedMonth)) {
      calendarResponse.value = response;
    }
  } catch {
    if (isCurrentCalendarRequest(requestId, token, userId, requestedMonth)) {
      calendarResponse.value = null;
      calendarError.value = true;
    }
  } finally {
    if (isCurrentCalendarRequest(requestId, token, userId, requestedMonth)) {
      calendarLoading.value = false;
    }
  }
}

function changeCalendarMonth(amount: number) {
  calendarMonth.value = addMonths(calendarMonth.value, amount);
}

const trends = computed(() => {
  if (isUsingApi.value && apiSession.progress.value) {
    return apiSession.progress.value.domains.map((row) => ({
      domain: row.domain,
      label: domainLabels[row.domain as CognitiveDomain] ?? row.domain,
      hasData: row.status !== "insufficient_data" && row.accuracy !== null,
      value: Math.round((row.accuracy ?? 0) * 100),
      detail: `${row.trial_count} 试次`,
    }));
  }

  const totals = new Map<CognitiveDomain, { correct: number; total: number }>(
    registryDomains.map((domain) => [domain, { correct: 0, total: 0 }]),
  );
  for (const record of store.taskScoreHistory) {
    const domain = taskBySlug(record.taskSlug)?.domain;
    if (!domain) {
      continue;
    }
    const aggregate = totals.get(domain)!;
    aggregate.correct += record.correctCount;
    aggregate.total += record.totalCount;
  }

  return registryDomains.map((domain) => {
    const aggregate = totals.get(domain)!;
    return {
      domain,
      label: domainLabels[domain],
      hasData: aggregate.total >= MIN_DOMAIN_TREND_TRIALS,
      value: aggregate.total === 0 ? 0 : Math.round((aggregate.correct / aggregate.total) * 100),
      detail: `${aggregate.total} 试次`,
    };
  });
});

interface ScoreHistoryRow {
  id: string;
  taskSlug: string;
  taskName: string;
  completedAt: string;
  correctCount: number;
  totalCount: number;
  accuracy: number | null;
  medianReactionMs: number | null;
}

const scoreHistory = computed<ScoreHistoryRow[]>(() => {
  if (isUsingApi.value) {
    return (apiSession.progress.value?.task_results ?? []).map((record, index) => ({
      id: `${record.task_slug}-${record.completed_at}-${index}`,
      taskSlug: record.task_slug,
      taskName: record.task_name,
      completedAt: record.completed_at,
      correctCount: record.correct_count,
      totalCount: record.trial_count,
      accuracy: record.accuracy,
      medianReactionMs: record.median_reaction_ms,
    }));
  }
  return store.taskScoreHistory.map((record) => ({
    id: record.id,
    taskSlug: record.taskSlug,
    taskName: taskBySlug(record.taskSlug)?.name ?? record.taskSlug,
    completedAt: record.completedAt,
    correctCount: record.correctCount,
    totalCount: record.totalCount,
    accuracy: record.accuracy,
    medianReactionMs: record.medianReactionMs,
  }));
});

function formatAccuracy(accuracy: number | null): string {
  return accuracy === null ? "未作答" : `${Math.round(accuracy * 100)}%`;
}

function formatCompletedAt(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("zh-CN", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

watch(
  () => auth.isAuthenticated,
  (authenticated) => {
    if (authenticated) {
      void apiSession.loadProgress();
    }
  },
  { immediate: true },
);

watch(
  [() => auth.token, () => auth.user?.id ?? null, () => calendarMonth.value],
  ([token, userId, month]) => {
    void loadCalendar(token, userId, month);
  },
  { immediate: true, flush: "sync" },
);

</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">Brain Health Lite</p>
        <h1>趋势</h1>
      </div>
    </header>

    <!-- Enhanced Stats Row -->
    <section class="summary-band">
      <div>
        <span class="metric-value">{{ liteScore }}</span>
        <span class="metric-label">个人趋势指数</span>
      </div>
      <div>
        <span class="metric-value">{{ completedSessions }}</span>
        <span class="metric-label">完成会话</span>
      </div>
      <div>
        <span class="metric-value">{{ store.progressPercent }}%</span>
        <span class="metric-label">今日进度</span>
      </div>
    </section>

    <!-- Domain Trends -->
    <section class="trend-list" aria-label="趋势状态">
      <div v-for="trend in trends" :key="trend.domain" class="trend-row">
        <span :id="`trend-label-${trend.domain}`">{{ trend.label }}</span>
        <progress
          v-if="trend.hasData"
          max="100"
          :value="trend.value"
          :aria-labelledby="`trend-label-${trend.domain}`"
        />
        <span v-else class="trend-empty" :data-testid="`trend-empty-${trend.domain}`">
          数据不足
        </span>
        <small v-if="trend.detail" class="trend-detail">{{ trend.detail }}</small>
      </div>
    </section>

    <section class="training-calendar-section" aria-label="训练月历">
      <h2>训练月历</h2>
      <p v-if="calendarLoading" class="trend-empty" data-testid="calendar-loading">正在加载训练月历…</p>
      <p v-else-if="calendarError" class="trend-empty" role="alert" data-testid="calendar-api-error">
        暂时无法加载训练月历，请稍后再试。
      </p>
      <MonthlyTrainingCalendar
        v-else
        :month="calendarMonth"
        :days="calendarDays"
        @previous-month="changeCalendarMonth(-1)"
        @next-month="changeCalendarMonth(1)"
      />
    </section>

    <!-- Score History -->
    <section class="score-history" data-testid="task-score-history" aria-label="训练成绩记录">
      <header class="score-history-header">
        <h2>训练成绩</h2>
        <span>{{ scoreHistory.length }} 条</span>
      </header>

      <p v-if="scoreHistory.length === 0" class="trend-empty" data-testid="task-score-empty">
        完成训练后，这里会保留每项任务的个人成绩。
      </p>

      <div v-else class="score-history-list">
        <article v-for="record in scoreHistory" :key="record.id" class="score-history-row">
          <div class="score-history-task">
            <strong>{{ record.taskName }}</strong>
            <span>{{ formatCompletedAt(record.completedAt) }}</span>
          </div>
          <dl class="score-history-metrics">
            <div>
              <dt>正确率</dt>
              <dd>{{ formatAccuracy(record.accuracy) }}</dd>
            </div>
            <div>
              <dt>正确 / 试次</dt>
              <dd>{{ record.correctCount }} / {{ record.totalCount }}</dd>
            </div>
            <div>
              <dt>中位反应</dt>
              <dd>{{ record.medianReactionMs === null ? "--" : `${record.medianReactionMs} ms` }}</dd>
            </div>
          </dl>
        </article>
      </div>
    </section>

    <p class="disclaimer">
      {{
        isUsingApi
          ? apiSession.progress.value?.brain_health_lite.disclaimer
          : "仅用于个人趋势跟踪，不显示疾病风险、智商或临床结论。"
      }}
    </p>
  </section>
</template>

<style scoped>
.training-calendar-section {
  margin-bottom: 1.5rem;
}

.training-calendar-section > h2 {
  margin: 0 0 0.75rem;
  font-size: 1.1rem;
}

</style>
