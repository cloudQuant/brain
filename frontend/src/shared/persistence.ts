import type { DailyPlan } from "../task-runtime/types";

/**
 * Local persistence for guest mode (FR-1) and same-day resume (FR-6).
 *
 * The store serializes a small slice of state to localStorage so a guest's
 * progress survives a reload on the same LOCAL day. On a new calendar day the
 * completed-task list is discarded and a fresh daily plan is built. All access
 * is guarded so private-mode browsers or SSR environments degrade silently.
 */

export const PERSISTENCE_VERSION = 1;
const STORAGE_KEY = `braindaily:state:v${PERSISTENCE_VERSION}`;

export type PlanStatus = DailyPlan["status"];

export interface PersistedState {
  version: number;
  planDate: string;
  lightMode: boolean;
  reducedMotion: boolean;
  soundEnabled: boolean;
  completedTaskSlugs: string[];
  completedSessions: number;
  planStatus: PlanStatus;
}

export function isPersistedState(value: unknown): value is PersistedState {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const v = value as Record<string, unknown>;
  return (
    v.version === PERSISTENCE_VERSION &&
    typeof v.planDate === "string" &&
    typeof v.lightMode === "boolean" &&
    typeof v.reducedMotion === "boolean" &&
    typeof v.soundEnabled === "boolean" &&
    Array.isArray(v.completedTaskSlugs) &&
    (v.completedTaskSlugs as unknown[]).every((s) => typeof s === "string") &&
    typeof v.completedSessions === "number" &&
    Number.isFinite(v.completedSessions) &&
    v.completedSessions >= 0 &&
    (v.planStatus === "ready" || v.planStatus === "active" || v.planStatus === "completed")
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
