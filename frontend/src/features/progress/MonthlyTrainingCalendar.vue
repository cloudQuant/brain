<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { taskBySlug } from "../../task-runtime/registry";
import { buildMonthGrid, type CalendarDayDto } from "./calendar";

const props = defineProps<{
  month: string;
  days: CalendarDayDto[];
}>();

defineEmits<{
  "previous-month": [];
  "next-month": [];
}>();

const selectedDate = ref<string | null>(null);
const weekdays = ["一", "二", "三", "四", "五", "六", "日"];

const grid = computed(() => buildMonthGrid(props.month));
const weeks = computed(() =>
  Array.from({ length: grid.value.length / 7 }, (_, index) => grid.value.slice(index * 7, index * 7 + 7)),
);
const daysByDate = computed(() => new Map(props.days.map((day) => [day.date, day])));
const selectedDay = computed(() =>
  selectedDate.value ? daysByDate.value.get(selectedDate.value) ?? null : null,
);
const monthLabel = computed(() => {
  const [year, month] = props.month.split("-");
  return `${year}年${Number(month)}月`;
});

watch(
  () => props.month,
  () => {
    selectedDate.value = null;
  },
);

function completionCount(date: string): number {
  return daysByDate.value.get(date)?.completed_count ?? 0;
}

function taskName(slug: string): string {
  return taskBySlug(slug)?.name ?? slug;
}
</script>

<template>
  <section class="monthly-calendar" data-testid="monthly-training-calendar" aria-labelledby="calendar-heading">
    <header class="calendar-header">
      <button
        type="button"
        class="month-button"
        aria-label="上个月"
        data-testid="calendar-previous-month"
        @click="$emit('previous-month')"
      >
        上个月
      </button>
      <h2 id="calendar-heading" data-testid="calendar-month-label">{{ monthLabel }}</h2>
      <button
        type="button"
        class="month-button"
        aria-label="下个月"
        data-testid="calendar-next-month"
        @click="$emit('next-month')"
      >
        下个月
      </button>
    </header>

    <table aria-label="训练日历">
      <thead>
        <tr>
          <th v-for="weekday in weekdays" :key="weekday" scope="col" :data-testid="`calendar-weekday-${weekday === '一' ? 'mon' : weekday}`">
            {{ weekday }}
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(week, weekIndex) in weeks" :key="weekIndex">
          <td v-for="(day, dayIndex) in week" :key="day?.date ?? `${weekIndex}-${dayIndex}`">
            <span v-if="!day" class="calendar-blank" :data-testid="`calendar-empty-${weekIndex}-${dayIndex}`" aria-hidden="true"></span>
            <button
              v-else
              type="button"
              class="calendar-day"
              :class="{ selected: selectedDate === day.date, active: completionCount(day.date) > 0 }"
              :aria-label="`${day.date}，完成 ${completionCount(day.date)} 项`"
              :aria-pressed="selectedDate === day.date"
              :data-testid="`calendar-day-${day.date}`"
              @click="selectedDate = day.date"
            >
              <span>{{ day.day }}</span>
              <small>完成 {{ completionCount(day.date) }} 项</small>
            </button>
          </td>
        </tr>
      </tbody>
    </table>

    <section
      class="selected-day"
      aria-live="polite"
      :data-testid="selectedDate && selectedDay ? 'calendar-selected-day' : undefined"
    >
      <template v-if="selectedDate && selectedDay">
        <h3>{{ selectedDate }} 完成的训练</h3>
        <ul>
          <li v-for="slug in selectedDay.completed_task_slugs" :key="slug">{{ taskName(slug) }}</li>
        </ul>
      </template>
      <p v-else-if="selectedDate" data-testid="calendar-selected-day-empty">当天没有完成训练。</p>
      <p v-else data-testid="calendar-selected-day-empty">选择日期查看完成的训练。</p>
    </section>
  </section>
</template>

<style scoped>
.monthly-calendar {
  padding: 1rem;
  border: 1px solid #dbe3ee;
  border-radius: 0.75rem;
  background: #fff;
}

.calendar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  margin-bottom: 0.75rem;
}

.calendar-header h2 {
  margin: 0;
  font-size: 1rem;
}

.month-button,
.calendar-day {
  border: 0;
  background: transparent;
  font: inherit;
}

.month-button {
  padding: 0.35rem 0.5rem;
  color: #2b5cc5;
  border-radius: 0.35rem;
}

.month-button:focus-visible,
.calendar-day:focus-visible {
  outline: 2px solid #2b5cc5;
  outline-offset: 2px;
}

table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}

th {
  padding-bottom: 0.35rem;
  color: #667085;
  font-size: 0.75rem;
  font-weight: 600;
}

td {
  height: 3.6rem;
  padding: 0.1rem;
  vertical-align: top;
}

.calendar-blank {
  display: block;
  height: 100%;
}

.calendar-day {
  display: flex;
  width: 100%;
  height: 100%;
  flex-direction: column;
  align-items: flex-start;
  padding: 0.35rem;
  border-radius: 0.4rem;
  color: #344054;
  text-align: left;
}

.calendar-day small {
  margin-top: auto;
  color: #98a2b3;
  font-size: 0.65rem;
}

.calendar-day.active {
  background: #e8f3ff;
  color: #124f97;
}

.calendar-day.active small {
  color: inherit;
}

.calendar-day.selected {
  box-shadow: inset 0 0 0 2px #2b5cc5;
}

.selected-day {
  min-height: 2.75rem;
  margin-top: 0.75rem;
  padding-top: 0.75rem;
  border-top: 1px solid #eaecf0;
}

.selected-day h3,
.selected-day p,
.selected-day ul {
  margin: 0;
}

.selected-day ul {
  margin-top: 0.4rem;
  padding-left: 1.25rem;
}
</style>
