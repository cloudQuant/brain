import type { DailyPlan, TaskScoreRecord } from "../task-runtime/types";
import { taskRegistry } from "../task-runtime/registry";

/**
 * Local persistence for guest mode (FR-1) and same-day resume (FR-6).
 *
 * The store serializes a small slice of state to localStorage so a guest's
 * progress survives a reload on the same LOCAL day. On a new calendar day the
 * completed-task list is discarded and a fresh daily plan is built. All access
 * is guarded so private-mode browsers or SSR environments degrade silently.
 */

// v2 launches the three former placeholder tasks. v1 completion records must
// not suppress their first playable session on the same calendar day.
export const PERSISTENCE_VERSION = 2;
const STORAGE_KEY = `braindaily:state:v${PERSISTENCE_VERSION}`;

export type PlanStatus = DailyPlan["status"];

export interface PersistedState {
  version: number;
  planDate: string;
  lightMode: boolean;
  reducedMotion: boolean;
  soundEnabled: boolean;
  difficultyLevel?: number;
  completedTaskSlugs: string[];
  completedSessions: number;
  planStatus: PlanStatus;
  /** User-selected daily subset. Missing means use the default recommendation. */
  selectedTaskSlugs?: string[];
  /** Optional so v2 completion-only records remain readable after the score rollout. */
  taskScoreHistory?: TaskScoreRecord[];
}

export function isPersistedState(value: unknown): value is PersistedState {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const v = value as Record<string, unknown>;
  const knownTaskSlugs = new Set(taskRegistry.map((task) => task.slug));
  const selectedTaskSlugs = v.selectedTaskSlugs;
  return (
    v.version === PERSISTENCE_VERSION &&
    typeof v.planDate === "string" &&
    typeof v.lightMode === "boolean" &&
    typeof v.reducedMotion === "boolean" &&
    typeof v.soundEnabled === "boolean" &&
    (v.difficultyLevel === undefined || (typeof v.difficultyLevel === "number" && 1 <= v.difficultyLevel && v.difficultyLevel <= 5)) &&
    Array.isArray(v.completedTaskSlugs) &&
    (v.completedTaskSlugs as unknown[]).every((s) => typeof s === "string") &&
    typeof v.completedSessions === "number" &&
    Number.isFinite(v.completedSessions) &&
    v.completedSessions >= 0 &&
    (v.planStatus === "ready" || v.planStatus === "active" || v.planStatus === "completed") &&
    (selectedTaskSlugs === undefined ||
      (Array.isArray(selectedTaskSlugs) &&
        selectedTaskSlugs.length > 0 &&
        selectedTaskSlugs.every(
          (slug) => typeof slug === "string" && knownTaskSlugs.has(slug),
        ) &&
        new Set(selectedTaskSlugs).size === selectedTaskSlugs.length)) &&
    (v.taskScoreHistory === undefined ||
      (Array.isArray(v.taskScoreHistory) && v.taskScoreHistory.every(isTaskScoreRecord)))
  );
}

function isTaskScoreRecord(value: unknown): value is TaskScoreRecord {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const record = value as Record<string, unknown>;
  return (
    typeof record.id === "string" &&
    typeof record.taskSlug === "string" &&
    typeof record.completedAt === "string" &&
    typeof record.correctCount === "number" &&
    Number.isInteger(record.correctCount) &&
    record.correctCount >= 0 &&
    typeof record.totalCount === "number" &&
    Number.isInteger(record.totalCount) &&
    record.totalCount >= 0 &&
    (record.accuracy === null ||
      (typeof record.accuracy === "number" && record.accuracy >= 0 && record.accuracy <= 1)) &&
    (record.medianReactionMs === null ||
      (typeof record.medianReactionMs === "number" && record.medianReactionMs >= 0))
  );
}

export function saveState(state: PersistedState): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // localStorage unavailable (private mode, quota, SSR) - degrade silently.
  }
}

export function loadState(): PersistedState | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return null;
    }
    const parsed = JSON.parse(raw) as unknown;
    return isPersistedState(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

export function clearState(): void {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // degrade silently
  }
}

export function todayDate(): string {
  // Local calendar day as YYYY-MM-DD, so the same-day resume boundary (FR-6)
  // follows the user's clock rather than UTC midnight.
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}
