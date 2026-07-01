export type CognitiveDomain =
  | "working_memory"
  | "attention_control"
  | "processing_speed"
  | "delayed_recall";

export interface TaskMetadata {
  slug: string;
  name: string;
  version: string;
  domain: CognitiveDomain;
  status: "stable" | "experimental" | "retired";
  defaultMinutes: number;
  inputModes: Array<"keyboard" | "touch" | "voice_optional">;
  accessibility: {
    largeTargets: boolean;
    reducedMotionSafe: boolean;
    colorBlindMode?: boolean;
    audioOptional?: boolean;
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
