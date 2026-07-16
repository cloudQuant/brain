import {
  buildDelayedRecallSet,
  isExactRecall,
  normalizeDelayedRecallConfig,
  plannedDelayMs,
  type Rng,
} from "./delayed-recall";

function sequenceRng(values: number[]): Rng {
  let index = 0;
  return () => {
    const value = values[index % values.length] as number;
    index += 1;
    return value;
  };
}

describe("delayed-recall", () => {
  it("normalizes word-count and delay settings", () => {
    expect(normalizeDelayedRecallConfig({ items: 5, delayMinutes: 3 })).toEqual({
      items: 5,
      delayMinutes: 3,
    });
    expect(normalizeDelayedRecallConfig({ items: 1, delayMinutes: 99 })).toEqual({
      items: 3,
      delayMinutes: 8,
    });
  });

  it("builds unique targets with equal-count non-target recall options", () => {
    const memorySet = buildDelayedRecallSet(5, sequenceRng([0.1, 0.8, 0.3, 0.6, 0.2]));

    expect(memorySet.targets).toHaveLength(5);
    expect(new Set(memorySet.targets).size).toBe(5);
    expect(memorySet.options).toHaveLength(10);
    expect(new Set(memorySet.options).size).toBe(10);
    expect(memorySet.targets.every((word) => memorySet.options.includes(word))).toBe(true);
  });

  it("scores only an exact target set as a correct delayed recall", () => {
    const targets = ["苹果", "月亮", "钥匙"];

    expect(isExactRecall(targets, ["钥匙", "苹果", "月亮"])).toBe(true);
    expect(isExactRecall(targets, ["苹果", "月亮"])).toBe(false);
    expect(isExactRecall(targets, ["苹果", "月亮", "钥匙", "雨伞"])).toBe(false);
    expect(isExactRecall(targets, ["苹果", "苹果", "月亮"])).toBe(false);
  });

  it("converts the planned delay from minutes to milliseconds", () => {
    expect(plannedDelayMs(3)).toBe(180_000);
  });
});
