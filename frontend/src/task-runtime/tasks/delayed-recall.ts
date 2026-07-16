/** Delayed word-recall task logic (FR-11). */

export interface DelayedRecallConfig {
  items: number;
  delayMinutes: number;
}

export interface DelayedRecallSet {
  targets: string[];
  options: string[];
}

/** A random source matching `Math.random`'s `[0, 1)` contract. */
export type Rng = () => number;

const MIN_ITEMS = 3;
const MAX_ITEMS = 9;
const MIN_DELAY_MINUTES = 1;
const MAX_DELAY_MINUTES = 8;

const RECALL_WORDS = [
  "苹果",
  "月亮",
  "雨伞",
  "钥匙",
  "火车",
  "花园",
  "海星",
  "书本",
  "窗户",
  "灯塔",
  "桥梁",
  "风筝",
  "茶杯",
  "邮票",
  "相机",
  "树叶",
  "贝壳",
  "时钟",
] as const;

/** Clamp external plan settings to the supported session-time recall range. */
export function normalizeDelayedRecallConfig(config: DelayedRecallConfig): DelayedRecallConfig {
  return {
    items: clampInteger(config.items, MIN_ITEMS, MAX_ITEMS, MIN_ITEMS),
    delayMinutes: clampInteger(
      config.delayMinutes,
      MIN_DELAY_MINUTES,
      MAX_DELAY_MINUTES,
      MIN_DELAY_MINUTES,
    ),
  };
}

/** Select study words and equal-count lures without duplicate cards. */
export function buildDelayedRecallSet(items: number, rng: Rng = Math.random): DelayedRecallSet {
  const count = clampInteger(items, MIN_ITEMS, MAX_ITEMS, MIN_ITEMS);
  const shuffledWords = shuffle([...RECALL_WORDS], rng);
  const targets = shuffledWords.slice(0, count);
  const lures = shuffledWords.slice(count, count * 2);

  return {
    targets,
    options: shuffle([...targets, ...lures], rng),
  };
}

/** A recall response is correct only when it contains every target and no lure. */
export function isExactRecall(targets: readonly string[], selected: readonly string[]): boolean {
  return (
    selected.length === targets.length &&
    new Set(selected).size === selected.length &&
    targets.every((word) => selected.includes(word))
  );
}

export function plannedDelayMs(delayMinutes: number): number {
  return delayMinutes * 60_000;
}

function shuffle<T>(items: T[], rng: Rng): T[] {
  const result = [...items];
  for (let index = result.length - 1; index > 0; index -= 1) {
    const swapIndex = Math.floor(rng() * (index + 1));
    [result[index], result[swapIndex]] = [result[swapIndex] as T, result[index] as T];
  }
  return result;
}

function clampInteger(value: number, minimum: number, maximum: number, fallback: number): number {
  if (!Number.isFinite(value)) {
    return fallback;
  }
  return Math.min(maximum, Math.max(minimum, Math.floor(value)));
}
