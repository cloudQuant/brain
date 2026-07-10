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
  brain_health_lite: { score: number; trend: string; disclaimer: string };
}

interface Envelope<T> {
  data: T;
}

interface ErrorEnvelope {
  error: { code: string; message: string; details?: unknown };
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (authToken) {
    headers.set("Authorization", `Bearer ${authToken}`);
  }
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch (cause) {
    throw new ApiError("network_error", "无法连接到服务，请稍后重试。", 0, { cause });
  }

  if (response.status === 204) {
    return null as T;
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

  createSession: (dailyPlanId: string) =>
    post<{ id: string; status: string }>("/sessions", { daily_plan_id: dailyPlanId }),

  createTaskRun: (sessionId: string, taskSlug: string, taskVersion: string) =>
    post<TaskRunDto>(`/sessions/${sessionId}/task-runs`, {
      task_slug: taskSlug,
      task_version: taskVersion,
    }),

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
};
