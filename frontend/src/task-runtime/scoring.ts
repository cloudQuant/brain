import type { TrialRecord, TrialScore } from "./types";

export function scoreTrials(trials: TrialRecord[]): TrialScore {
  if (trials.length === 0) {
    return {
      accuracy: null,
      correctCount: 0,
      totalCount: 0,
      medianReactionMs: null,
    };
  }

  const correctCount = trials.filter((trial) => trial.correct).length;
  const reactionTimes = trials
    .map((trial) => trial.reactionMs)
    .filter((reactionMs): reactionMs is number => typeof reactionMs === "number")
    .sort((a, b) => a - b);

  return {
    accuracy: Number((correctCount / trials.length).toFixed(4)),
    correctCount,
    totalCount: trials.length,
    medianReactionMs: median(reactionTimes),
  };
}

function median(values: number[]): number | null {
  if (values.length === 0) {
    return null;
  }
  const midpoint = Math.floor(values.length / 2);
  if (values.length % 2 === 1) {
    return values[midpoint];
  }
  return Math.round((values[midpoint - 1] + values[midpoint]) / 2);
}
