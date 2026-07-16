/**
 * Typed API client for the BrainDaily backend (AD-6 uniform envelope).
 *
 * Every endpoint returns the `data` payload on success and throws `ApiError`
 * (carrying the machine-readable `code`) on failure, so feature modules map
 * codes to localized copy instead of parsing HTTP status. The auth token is
 * held in module state and mirrored to localStorage by the auth store.
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export class ApiError extends Error {
  constructor(
    public code: string,
    message: string,
    public status: number,
    public details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

let authToken: string | null = null;

export function setAuthToken(token: string | null): void {
  authToken = token;
}

export function getAuthToken(): string | null {
  return authToken;
}

export interface UserDto {
  id: string;
  email: string;
  display_name: string;
  birth_year: number | null;
  preferences: Record<string, unknown>;
  status: string;
  created_at: string;
}

export interface AuthResponse {
  user: UserDto;
  access_token: string;
  token_type: string;
}

export interface TaskDto {
  slug: string;
  name: string;
  version: string;
  domain: string;
  status: string;
  default_minutes: number;
  input_modes: string[];
  accessibility: Record<string, unknown>;
  scoring_version: string;
  telemetry_schema: string;
  description: string;
}

export interface DailyPlanItemDto {
  id: string;
  sequence: number;
  task_slug: string;
  task_version: string;
  domain: string;
  estimated_minutes: number;
  config: Record<string, unknown>;
}

export interface DailyPlanDto {
  id: string;
  user_id: string;
  plan_date: string;
  status: string;
  estimated_minutes: number;
  items: DailyPlanItemDto[];
}

export interface TaskRunDto {
  id: string;
  task_slug: string;
  task_version: string;
  started_at: string;
  completed_at: string | null;
  trial_count: number;
}

/** A session with its task runs (POST /sessions start-or-resume, GET resumable). */
export interface SessionDto {
  id: string;
  daily_plan_id: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  task_runs: TaskRunDto[];
}

export interface TrialDto {
  trial_index: number;
  stimulus: Record<string, unknown>;
  response: Record<string, unknown>;
  correct: boolean;
  reaction_ms: number | null;
}

export interface DomainTrendDto {
  domain: string;
  trial_count: number;
  accuracy: number | null;
  status: string;
}

export interface TaskResultDto {
  task_slug: string;
  task_name: string;
  domain: string;
  trial_count: number;
  correct_count: number;
  accuracy: number | null;
  median_reaction_ms: number | null;
  completed_at: string;
}

export interface OutgoingGrantDto {
  viewer_user_id: string;
  viewer_email: string;
  status: string;
}

export interface IncomingGrantDto {
  user_id: string;
  user_email: string;
  status: string;
}

export interface FamilySummaryDto {
  user_id: string;
  completed_sessions: number;
  total_trials: number;
  overall_accuracy: number | null;
  trend: string;
  disclaimer: string;
}

export interface ProgressSummaryDto {
  user_id: string;
  completed_sessions: number;
  trial_count: number;
  overall_accuracy: number | null;
  domains: DomainTrendDto[];
  task_results: TaskResultDto[];
  brain_health_lite: { score: number; trend: string; disclaimer: string };
}

interface Envelope<T> {
  data: T;
}

interface ErrorEnvelope {
  error: { code: string; message: string; details?: unknown };
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const timeoutMs = Number(import.meta.env.VITE_API_TIMEOUT_MS ?? 15000);
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const headers = new Headers(options.headers);
  if (authToken) {
    headers.set("Authorization", `Bearer ${authToken}`);
  }
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers, signal: controller.signal });
  } catch (cause) {
    clearTimeout(timeoutId);
    // Distinguish abort from network errors
    if (cause instanceof DOMException && cause.name === "AbortError") {
      throw new ApiError("timeout", "请求超时，请稍后重试。", 0, { cause });
    }
    throw new ApiError("network_error", "无法连接到服务，请稍后重试。", 0, { cause });
  } finally {
    clearTimeout(timeoutId);
  }

  if (response.status === 204) {
    return null as unknown as T;
  }

  const text = await response.text();
  const parsed = text ? (JSON.parse(text) as Envelope<T> | ErrorEnvelope) : null;

  if (!response.ok) {
    const error = (parsed as ErrorEnvelope | null)?.error;
    throw new ApiError(
      error?.code ?? "http_error",
      error?.message ?? response.statusText,
      response.status,
      error?.details,
    );
  }

  return (parsed as Envelope<T>).data;
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

function get<T>(path: string): Promise<T> {
  return request<T>(path, { method: "GET" });
}

export interface RegisterPayload {
  email: string;
  password: string;
  display_name?: string;
  birth_year?: number | null;
}

export const api = {
  register: (payload: RegisterPayload) =>
    post<AuthResponse>("/auth/register", payload),

  login: (email: string, password: string) =>
    post<AuthResponse>("/auth/login", { email, password }),

  me: () => get<UserDto>("/me"),

  tasks: () => get<TaskDto[]>("/tasks"),

  todayPlan: () => get<DailyPlanDto>("/daily-plans/today"),

  updateTodayPlanSelection: (selectedTaskSlugs: string[]) =>
    put<DailyPlanDto>("/daily-plans/today", { selected_task_slugs: selectedTaskSlugs }),

  createSession: (dailyPlanId: string) =>
    post<SessionDto>("/sessions", { daily_plan_id: dailyPlanId }),

  /** FR-6: return the active/interrupted session for a plan, or null if none. */
  resumableSession: async (dailyPlanId: string): Promise<SessionDto | null> => {
    try {
      return await get<SessionDto>(
        `/sessions/resumable?daily_plan_id=${encodeURIComponent(dailyPlanId)}`,
      );
    } catch (error) {
      // 404 means no resumable session - a normal state, not an error.
      if (error instanceof ApiError && error.status === 404) {
        return null;
      }
      throw error;
    }
  },

  /** FR-6: mark an in-progress session interrupted (pause/exit). */
  interruptSession: (sessionId: string) =>
    request<SessionDto>(`/sessions/${sessionId}`, {
      method: "PATCH",
      body: JSON.stringify({ status: "interrupted" }),
    }),

  createTaskRun: (sessionId: string, taskSlug: string, taskVersion: string) =>
    post<TaskRunDto>(`/sessions/${sessionId}/task-runs`, {
      task_slug: taskSlug,
      task_version: taskVersion,
    }),

  /** FR-6: mark a task run finished so resume skips it (no re-scoring). */
  completeTaskRun: (sessionId: string, taskRunId: string) =>
    post<{ id: string; task_slug: string; completed_at: string | null }>(
      `/sessions/${sessionId}/task-runs/${taskRunId}/complete`,
    ),

  submitTrials: (sessionId: string, taskRunId: string, trials: TrialDto[]) =>
    post<{ accepted: number }>(
      `/sessions/${sessionId}/task-runs/${taskRunId}/trials:batch`,
      { trials },
    ),

  completeSession: (sessionId: string) =>
    post<{ id: string; status: string; accuracy: number }>(
      `/sessions/${sessionId}/complete`,
    ),

  progress: () => get<ProgressSummaryDto>("/progress/summary"),

  exportData: () => post<Record<string, unknown>>("/data/export"),

  deleteAccount: () =>
    request<null>("/me", {
      method: "DELETE",
      body: JSON.stringify({ confirm: "DELETE" }),
    }),

  logout: () =>
    post<{ message: string }>("/auth/logout"),

  grantConsent: (viewerEmail: string) =>
    post<{ grant_id: string; viewer_user_id: string }>("/consent-grants", {
      viewer_email: viewerEmail,
    }),

  revokeConsent: (viewerUserId: string) =>
    request<null>(`/consent-grants/${viewerUserId}`, { method: "DELETE" }),

  listOutgoingGrants: () => get<OutgoingGrantDto[]>("/consent-grants"),

  listIncomingGrants: () => get<IncomingGrantDto[]>("/consent-grants/incoming"),

  familySummary: (userId: string) =>
    get<FamilySummaryDto>(`/family/summary/${userId}`),

  generateMonthlyReport: (userId: string) =>
    post<Record<string, unknown>>(`/family/report/monthly?user_id=${encodeURIComponent(userId)}`),
};

// ============================================================
// EPIC-1: Baseline Assessment DTOs
// ============================================================

export interface BaselineTaskResultDto {
  task_slug: string;
  accuracy: number;
  median_reaction_ms: number | null;
  total_trials: number;
  completed: boolean;
}

export interface BaselineProfileDto {
  id: string;
  user_id: string;
  domain_scores: Record<string, number>;
  recommended_level: Record<string, number>;
  baseline_status: string;
  assessed_at: string;
  disclaimer: string;
}

// ============================================================
// EPIC-2: Gamification DTOs
// ============================================================

export interface AchievementDefinitionDto {
  id: string;
  title: string;
  description: string;
  category: string;
  icon: string;
  criteria: Record<string, unknown>;
  sort_order: number;
}

export interface UserAchievementDto {
  id: string;
  achievement_id: string;
  achievement_title: string;
  achievement_icon: string;
  unlocked_at: string;
  metadata: Record<string, unknown>;
}

export interface StreakInfoDto {
  user_id: string;
  current_streak: number;
  longest_streak: number;
  last_training_date: string | null;
}

// ============================================================
// EPIC-3: Reminder DTOs
// ============================================================

export interface ReminderPreferenceDto {
  enabled: boolean;
  preferred_time: string;
  timezone: string;
  days_of_week: number[];
  message_template: string;
  sound_enabled: boolean;
}

export interface ReminderPreferenceRequest {
  enabled?: boolean;
  preferred_time?: string;
  timezone?: string;
  days_of_week?: number[];
  message_template?: string;
  sound_enabled?: boolean;
}

export interface ProgressCalendarDayDto {
  date: string;
  completed_task_slugs: string[];
  completed_count: number;
}

export interface ProgressCalendarDto {
  month: string;
  days: ProgressCalendarDayDto[];
}

// ============================================================
// EPIC-5: Offline Sync DTOs
// ============================================================

export interface OfflineSyncPayload {
  trials: TrialDto[];
  session_id: string;
  daily_plan_id: string;
}

export interface OfflineSyncResultDto {
  status: string;
  received_at: string;
  accepted_trials: number;
}

// ============================================================
// EPIC-10: Wellbeing DTOs
// ============================================================

export interface MoodEntryDto {
  id: string;
  mood_score: number;
  energy_level: number;
  stress_level: number;
  sleep_hours: number | null;
  sleep_quality: number | null;
  tags: string[];
  note: string | null;
  created_at: string;
}

export interface MoodHistoryDto {
  entries: MoodEntryDto[];
  average_mood: number;
  average_energy: number;
  average_stress: number;
  average_sleep_hours: number | null;
  trend: "improving" | "stable" | "declining";
}

// ============================================================
// EPIC-12: Data Retention DTOs
// ============================================================

export interface DataRetentionDto {
  user_id: string;
  retention_days: number;
  auto_delete_after: string | null;
}

// ============================================================
// API Client Extensions
// ============================================================

/** EPIC-1: Baseline Assessment */
export const apiBaseline = {
  submitResults: (results: BaselineTaskResultDto[], selfReport: Record<string, unknown>) =>
    post<BaselineProfileDto>("/baseline/results", { results, self_report: selfReport }),
  getProfile: () => get<BaselineProfileDto>("/baseline/profile"),
};

/** EPIC-2: Gamification */
export const apiGamification = {
  getStreak: () => get<StreakInfoDto>("/gamification/streak"),
  listAchievements: () => get<UserAchievementDto[]>("/gamification/achievements"),
};

/** EPIC-3: Reminders */
export const apiReminders = {
  getPreference: () => get<ReminderPreferenceDto | null>("/reminders/preference"),
  updatePreference: (payload: Partial<ReminderPreferenceDto>) =>
    put<ReminderPreferenceDto>("/reminders/preference", payload),
};

/** Core progress calendar. */
export const apiProgress = {
  getCalendar: (month: string, timezone: string, utcOffsetMinutes: number) =>
    get<ProgressCalendarDto>(
      `/progress/calendar?month=${encodeURIComponent(month)}&timezone=${encodeURIComponent(timezone)}&utc_offset_minutes=${encodeURIComponent(String(utcOffsetMinutes))}`,
    ),
};

/** EPIC-5: Offline Sync */
export const apiOffline = {
  syncTrials: (payload: OfflineSyncPayload) =>
    post<OfflineSyncResultDto>("/sessions/sync-offline", payload),
};

/** EPIC-10: Wellbeing */
export const apiWellbeing = {
  logMood: (payload: {
    mood_score?: number;
    energy_level?: number;
    stress_level?: number;
    sleep_hours?: number | null;
    sleep_quality?: number | null;
    tags?: string[];
    note?: string | null;
  }) => post<MoodEntryDto>("/wellbeing/mood", payload),
  getMoodHistory: (days = 30) => get<MoodHistoryDto>(`/wellbeing/mood/history?days=${days}`),
};

/** EPIC-12: Data Retention */
export const apiDataRetention = {
  getRetention: () => get<DataRetentionDto>("/data/retention"),
  updateRetention: (days: number) =>
    request<DataRetentionDto>(`/data/retention?days=${days}`, { method: "PUT" }),
};

// EPIC-15: Experiment Framework DTOs
export interface FeatureFlagDto {
  key: string;
  enabled: boolean;
  status: string;
  rollout_percentage: number;
  description: string;
}

export interface ExperimentAssignmentDto {
  experiment_key: string;
  variant: string;
  user_id: string;
}

export interface ExperimentResultsDto {
  experiment_key: string;
  results: Record<string, number>;
}

// Helper for PUT requests
function put<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: "PUT",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

// ============================================================
// EPIC-15: Experiment Framework API
// ============================================================

export const apiExperiments = {
  listFlags: () => get<FeatureFlagDto[]>("/experiments/flags"),
  checkFlag: (key: string) => get<{ key: string; enabled: boolean }>(`/experiments/flags/${encodeURIComponent(key)}/status`),
  assignExperiment: (experimentKey: string) =>
    post<ExperimentAssignmentDto>("/experiments/assign", { experiment_key: experimentKey }),
  getResults: (experimentKey: string) =>
    get<ExperimentResultsDto>(`/experiments/results/${encodeURIComponent(experimentKey)}`),
};
