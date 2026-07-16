import type { TaskScoreRecord } from "../../task-runtime/types";

export interface CalendarDayDto {
  date: string;
  completed_task_slugs: string[];
  completed_count: number;
}

export interface CalendarMonthDto {
  month: string;
  days: CalendarDayDto[];
}

export interface CalendarGridDay {
  date: string;
  day: number;
}

function monthParts(month: string): { year: number; monthIndex: number } {
  const matched = /^(\d{4})-(\d{2})$/.exec(month);
  if (!matched) {
    throw new Error(`Invalid month key: ${month}`);
  }
  const year = Number(matched[1]);
  const monthIndex = Number(matched[2]) - 1;
  if (monthIndex < 0 || monthIndex > 11) {
    throw new Error(`Invalid month key: ${month}`);
  }
  return { year, monthIndex };
}

function dateKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function currentMonthKey(date = new Date()): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

export function addMonths(month: string, amount: number): string {
  const { year, monthIndex } = monthParts(month);
  return currentMonthKey(new Date(year, monthIndex + amount, 1));
}

export function buildMonthGrid(month: string): Array<CalendarGridDay | null> {
  const { year, monthIndex } = monthParts(month);
  const firstDay = new Date(year, monthIndex, 1);
  const leadingBlanks = (firstDay.getDay() + 6) % 7;
  const dayCount = new Date(year, monthIndex + 1, 0).getDate();
  const cellCount = Math.ceil((leadingBlanks + dayCount) / 7) * 7;

  return Array.from({ length: cellCount }, (_, index) => {
    const day = index - leadingBlanks + 1;
    if (day < 1 || day > dayCount) {
      return null;
    }
    const date = new Date(year, monthIndex, day);
    return { date: dateKey(date), day };
  });
}

export function aggregateGuestCalendarDays(
  records: TaskScoreRecord[],
  month: string,
): CalendarDayDto[] {
  const grouped = new Map<string, Set<string>>();

  for (const record of records) {
    const completedAt = new Date(record.completedAt);
    if (Number.isNaN(completedAt.getTime())) {
      continue;
    }
    const date = dateKey(completedAt);
    if (!date.startsWith(`${month}-`)) {
      continue;
    }
    const slugs = grouped.get(date) ?? new Set<string>();
    slugs.add(record.taskSlug);
    grouped.set(date, slugs);
  }

  return [...grouped.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([date, slugs]) => {
      const completed_task_slugs = [...slugs].sort();
      return {
        date,
        completed_task_slugs,
        completed_count: completed_task_slugs.length,
      };
    });
}
