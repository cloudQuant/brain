export type CognitiveDomain =
  | "working_memory"
  | "attention_control"
  | "processing_speed"
  | "delayed_recall"
  | "language"
  | "visual_spatial"
  | "executive_function"
  | "wellbeing_reflection";

export type InputMode = "keyboard" | "touch" | "voice_optional" | "audio_required";

/** Cognitive difficulty levels mapped to education stages. */
export type DifficultyLevel = 1 | 2 | 3 | 4 | 5;

export const DIFFICULTY_LABELS: Record<DifficultyLevel, string> = {
  1: "小学",
  2: "中学",
  3: "高中",
  4: "大学",
  5: "研究生",
};

export interface TaskMetadata {
  slug: string;
  name: string;
  version: string;
  domain: CognitiveDomain;
  status: "stable" | "experimental" | "retired";
  defaultMinutes: number;
  defaultDifficulty: DifficultyLevel;
  inputModes: Array<InputMode>;
  accessibility: {
    largeTargets: boolean;
    reducedMotionSafe?: boolean;
    colorBlindMode?: boolean;
    audioOptional?: boolean;
    audioRequired?: boolean;
  };
  description: string;
}

export interface DailyPlanItem {
  id: string;
  sequence: number;
  taskSlug: string;
  taskVersion: string;
  domain: CognitiveDomain;
  estimatedMinutes: number;
  config: Record<string, unknown>;
}

export interface DailyPlan {
  id: string;
  planDate: string;
  status: "ready" | "active" | "completed";
  estimatedMinutes: number;
  items: DailyPlanItem[];
}

export interface TrialRecord {
  trialIndex: number;
  stimulus: Record<string, unknown>;
  response: Record<string, unknown>;
  correct: boolean;
  reactionMs: number | null;
}

export interface TrialScore {
  accuracy: number | null;
  correctCount: number;
  totalCount: number;
  medianReactionMs: number | null;
}

/** One completed task's compact score summary for the personal trend view. */
export interface TaskScoreRecord {
  id: string;
  taskSlug: string;
  completedAt: string;
  correctCount: number;
  totalCount: number;
  accuracy: number | null;
  medianReactionMs: number | null;
}
