import { scoreTrials } from "./scoring";
import type { TrialRecord } from "./types";

const trials: TrialRecord[] = [
  {
    trialIndex: 1,
    stimulus: { position: 4 },
    response: { key: "match" },
    correct: true,
    reactionMs: 730,
  },
  {
    trialIndex: 2,
    stimulus: { position: 2 },
    response: { key: "none" },
    correct: false,
    reactionMs: 980,
  },
  {
    trialIndex: 3,
    stimulus: { position: 7 },
    response: { key: "match" },
    correct: true,
    reactionMs: 710,
  },
];

describe("scoreTrials", () => {
  it("computes accuracy and median reaction time", () => {
    const score = scoreTrials(trials);

    expect(score.accuracy).toBeCloseTo(0.6667, 4);
    expect(score.correctCount).toBe(2);
    expect(score.medianReactionMs).toBe(730);
  });

  it("returns null reaction time when there are no timed trials", () => {
    expect(scoreTrials([])).toEqual({
      accuracy: null,
      correctCount: 0,
      totalCount: 0,
      medianReactionMs: null,
    });
  });
});
