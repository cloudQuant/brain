import {
  buildSchulteGrid,
  isComplete,
  isCorrectClick,
  nextExpected,
  normalizeGridSize,
  targetCount,
} from "./schulte";

function sequenceRng(values: number[]): () => number {
  let index = 0;
  return () => {
    const value = values[index % values.length] as number;
    index += 1;
    return value;
  };
}

function isPermutation(values: number[], expected: number[]): boolean {
  if (values.length !== expected.length) {
    return false;
  }
  const sorted = [...values].sort((a, b) => a - b);
  return sorted.every((value, index) => value === expected[index]);
}

describe("schulte", () => {
  describe("normalizeGridSize", () => {
    it("accepts 3, 4, 5", () => {
      expect(normalizeGridSize(3)).toBe(3);
      expect(normalizeGridSize(4)).toBe(4);
      expect(normalizeGridSize(5)).toBe(5);
    });

    it("rejects unsupported sizes", () => {
      expect(() => normalizeGridSize(2)).toThrow(/gridSize/);
      expect(() => normalizeGridSize(6)).toThrow(/gridSize/);
      expect(() => normalizeGridSize(3.5)).toThrow(/gridSize/);
    });
  });

  describe("buildSchulteGrid", () => {
    it("produces a permutation of 1..size² for a 3x3 grid", () => {
      const grid = buildSchulteGrid(3);
      expect(grid).toHaveLength(9);
      expect(isPermutation(grid, [1, 2, 3, 4, 5, 6, 7, 8, 9])).toBe(true);
    });

    it("produces a permutation of 1..16 for a 4x4 grid", () => {
      const grid = buildSchulteGrid(4);
      expect(grid).toHaveLength(16);
      expect(isPermutation(grid, Array.from({ length: 16 }, (_, i) => i + 1))).toBe(true);
    });

    it("does not mutate across calls (deterministic with seeded rng)", () => {
      const rngA = sequenceRng([0.4, 0.1, 0.9, 0.3, 0.7, 0.2, 0.6, 0.5, 0.8]);
      const rngB = sequenceRng([0.4, 0.1, 0.9, 0.3, 0.7, 0.2, 0.6, 0.5, 0.8]);
      expect(buildSchulteGrid(3, rngA)).toEqual(buildSchulteGrid(3, rngB));
    });

    it("shuffles rather than returning identity order", () => {
      // Over many builds with a real-ish rng, identity order is astronomically
      // unlikely; assert at least one build is non-identity.
      let anyShuffled = false;
      for (let i = 0; i < 20; i += 1) {
        const grid = buildSchulteGrid(4);
        if (!grid.every((value, index) => value === index + 1)) {
          anyShuffled = true;
          break;
        }
      }
      expect(anyShuffled).toBe(true);
    });
  });

  describe("click validation and completion", () => {
    const grid = [9, 4, 1, 5, 2, 7, 3, 8, 6];

    it("nextExpected starts at 1 and increments", () => {
      expect(nextExpected(0)).toBe(1);
      expect(nextExpected(3)).toBe(4);
    });

    it("isCorrectClick is true only for the cell holding the next number", () => {
      // next expected is 1, which is at index 2
      expect(isCorrectClick(grid, 2, 0)).toBe(true);
      expect(isCorrectClick(grid, 0, 0)).toBe(false);
      // after 1 correct, next expected is 2 at index 4
      expect(isCorrectClick(grid, 4, 1)).toBe(true);
    });

    it("isComplete is true only when all cells are done", () => {
      expect(isComplete(0, 3)).toBe(false);
      expect(isComplete(8, 3)).toBe(false);
      expect(isComplete(9, 3)).toBe(true);
    });

    it("targetCount is size²", () => {
      expect(targetCount(3)).toBe(9);
      expect(targetCount(5)).toBe(25);
    });
  });
});
