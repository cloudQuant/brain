import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setAuthToken } from "../../shared/api";
import { useAuthStore } from "../../shared/useAuthStore";
import { useTrainingStore } from "../../shared/useTrainingStore";
import ProgressView from "./ProgressView.vue";

const nativeFetch = globalThis.fetch;

beforeEach(() => {
  localStorage.clear();
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
  setAuthToken(null);
  globalThis.fetch = nativeFetch;
});

function jsonResponse(data: unknown): Response {
  return new Response(JSON.stringify({ data }), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

function authenticatedUser(id: string) {
  return {
    id,
    email: `${id}@example.com`,
    display_name: id,
    birth_year: null,
    preferences: {},
    status: "active",
    created_at: "2024-01-01T00:00:00Z",
  };
}

function setAuthenticatedSession(pinia = createPinia()) {
  setActivePinia(pinia);
  const auth = useAuthStore();
  auth.token = "token-a";
  auth.user = authenticatedUser("user-1");
  return pinia;
}

function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}

function successfulProgressFetch(calendarDays: unknown[] = []) {
  return vi.fn((input: RequestInfo | URL) => {
    const path = String(input);
    if (path.includes("/progress/calendar?")) {
      const month = new URL(path, "http://localhost").searchParams.get("month");
      return Promise.resolve(jsonResponse({ month, days: calendarDays }));
    }
    if (path.endsWith("/progress/summary")) {
      return Promise.resolve(jsonResponse({
        user_id: "user-1",
        completed_sessions: 0,
        trial_count: 0,
        overall_accuracy: null,
        domains: [],
        task_results: [],
        brain_health_lite: { score: 0, trend: "stable", disclaimer: "仅供参考" },
      }));
    }
    if (path.endsWith("/progress/brain-age")) {
      return Promise.resolve(jsonResponse({
        chronological_age: 30,
        brain_age: 30,
        age_gap: 0,
        confidence_interval: "±1",
        sessions_analyzed: 0,
        disclaimer: "仅供参考",
      }));
    }
    if (path.endsWith("/progress/radar")) {
      return Promise.resolve(jsonResponse({ labels: [], values: [], max_values: [] }));
    }
    if (path.endsWith("/progress/trends")) {
      return Promise.resolve(jsonResponse({
        daily_scores: [],
        weekly_trend: "stable",
        weekly_change_percent: 0,
        best_day: "--",
        worst_day: "--",
      }));
    }
    throw new Error(`Unexpected request: ${path}`);
  });
}

function progressFetchWithCalendarResponses(calendarResponses: Promise<Response>[]) {
  const fallbackFetch = successfulProgressFetch();
  let calendarRequestCount = 0;
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    if (!String(input).includes("/progress/calendar?")) {
      return fallbackFetch(input);
    }
    const response = calendarResponses[calendarRequestCount];
    calendarRequestCount += 1;
    return response ?? Promise.reject(new Error("Unexpected calendar request"));
  });
  return { fetchMock, calendarRequestCount: () => calendarRequestCount };
}

function currentMonthAndDate() {
  const now = new Date();
  const month = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  return { month, date: `${month}-15` };
}

function trendRow(wrapper: ReturnType<typeof mount>, domain: string): HTMLElement {
  const label = wrapper.get(`#trend-label-${domain}`).element;
  const row = label.parentElement;
  if (!(row instanceof HTMLElement)) {
    throw new Error(`trend row not found for ${domain}`);
  }
  return row;
}

interface DeferredCalendarCall {
  authorization: string | null;
  response: ReturnType<typeof deferred<Response>>;
}

describe("ProgressView", () => {
  it("aggregates guest score history by registry domain with real accuracy and sample size", () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const store = useTrainingStore();
    const completedAt = "2026-07-16T08:00:00.000Z";

    for (const score of [
      { taskSlug: "visual-n-back", correctCount: 2, totalCount: 3, accuracy: 0 },
      { taskSlug: "digit-span", correctCount: 3, totalCount: 3, accuracy: 0 },
      { taskSlug: "word-fluency", correctCount: 4, totalCount: 5, accuracy: 0 },
      { taskSlug: "precision-reaction", correctCount: 1, totalCount: 5, accuracy: 1 },
    ]) {
      store.recordTaskScore({
        ...score,
        completedAt,
        medianReactionMs: null,
      });
    }

    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });

    expect(trendRow(wrapper, "working_memory").querySelector("progress")?.getAttribute("value")).toBe("83");
    expect(trendRow(wrapper, "working_memory").textContent).toContain("6 试次");
    expect(trendRow(wrapper, "language").querySelector("progress")?.getAttribute("value")).toBe("80");
    expect(trendRow(wrapper, "language").textContent).toContain("5 试次");
    expect(trendRow(wrapper, "processing_speed").querySelector("progress")?.getAttribute("value")).toBe("20");
    expect(trendRow(wrapper, "visual_spatial").textContent).toContain("数据不足");
    expect(trendRow(wrapper, "visual_spatial").textContent).toContain("0 试次");

    for (const domain of [
      "working_memory",
      "attention_control",
      "processing_speed",
      "delayed_recall",
      "language",
      "visual_spatial",
      "executive_function",
      "wellbeing_reflection",
    ]) {
      expect(wrapper.find(`#trend-label-${domain}`).exists()).toBe(true);
    }
  });

  it("keeps a guest domain insufficient until its aggregated sample reaches five trials", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const store = useTrainingStore();
    store.recordTaskScore({
      taskSlug: "stroop",
      completedAt: "2026-07-16T08:00:00.000Z",
      correctCount: 4,
      totalCount: 4,
      accuracy: 1,
      medianReactionMs: null,
    });

    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });

    expect(trendRow(wrapper, "attention_control").querySelector("progress")).toBeNull();
    expect(trendRow(wrapper, "attention_control").textContent).toContain("数据不足");
    expect(trendRow(wrapper, "attention_control").textContent).toContain("4 试次");

    store.recordTaskScore({
      taskSlug: "schulte-table",
      completedAt: "2026-07-16T08:01:00.000Z",
      correctCount: 0,
      totalCount: 1,
      accuracy: 0,
      medianReactionMs: null,
    });
    await wrapper.vm.$nextTick();

    expect(trendRow(wrapper, "attention_control").querySelector("progress")?.getAttribute("value")).toBe("80");
    expect(trendRow(wrapper, "attention_control").textContent).toContain("5 试次");
  });

  it("shows a completed task score from local training history", () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const store = useTrainingStore();
    store.recordTaskScore({
      taskSlug: "visual-n-back",
      completedAt: "2026-07-12T08:00:00.000Z",
      correctCount: 8,
      totalCount: 12,
      accuracy: 0.6667,
      medianReactionMs: 740,
    });

    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });

    expect(wrapper.find('[data-testid="task-score-history"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="task-score-history"]').text()).toContain("Visual N-Back");
    expect(wrapper.find('[data-testid="task-score-history"]').text()).toContain("67%");
    expect(wrapper.find('[data-testid="task-score-history"]').text()).toContain("8 / 12");
    expect(wrapper.find('[data-testid="task-score-history"]').text()).toContain("740 ms");
  });

  it("uses guest score history to render two completed tasks and their selected-day names", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const store = useTrainingStore();
    const now = new Date();
    const date = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-15`;
    const completedAt = new Date(now.getFullYear(), now.getMonth(), 15, 12).toISOString();
    for (const taskSlug of ["stroop", "visual-search"]) {
      store.recordTaskScore({
        taskSlug,
        completedAt,
        correctCount: 1,
        totalCount: 1,
        accuracy: 1,
        medianReactionMs: null,
      });
    }

    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });

    expect(wrapper.get(`[data-testid="calendar-day-${date}"]`).text()).toContain("完成 2 项");
    await wrapper.get(`[data-testid="calendar-day-${date}"]`).trigger("click");
    expect(wrapper.get('[data-testid="calendar-selected-day"]').text()).toContain("Stroop");
    expect(wrapper.get('[data-testid="calendar-selected-day"]').text()).toContain("Visual Search");
  });

  it("loads an authenticated empty month with browser timezone parameters and reloads when navigating", async () => {
    const fetchMock = successfulProgressFetch();
    globalThis.fetch = fetchMock;
    const pinia = setAuthenticatedSession();

    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });
    await flushPromises();

    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const offset = -new Date().getTimezoneOffset();
    const initialRequest = fetchMock.mock.calls.find(([path]) => String(path).includes("/progress/calendar?"));
    expect(String(initialRequest?.[0])).toContain(`timezone=${encodeURIComponent(timezone)}`);
    expect(String(initialRequest?.[0])).toContain(`utc_offset_minutes=${offset}`);
    expect(wrapper.get('[data-testid="monthly-training-calendar"]').text()).toContain("完成 0 项");

    await wrapper.get('[data-testid="calendar-next-month"]').trigger("click");
    await flushPromises();

    expect(fetchMock.mock.calls.filter(([path]) => String(path).includes("/progress/calendar?"))).toHaveLength(2);
  });

  it("keeps core progress renderable with the current backend progress payloads", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const path = String(input);
      if (path.includes("/progress/calendar?")) {
        const month = new URL(path, "http://localhost").searchParams.get("month");
        return Promise.resolve(jsonResponse({ month, days: [] }));
      }
      if (path.endsWith("/progress/summary")) {
        return Promise.resolve(jsonResponse({
          user_id: "user-1",
          completed_sessions: 1,
          trial_count: 4,
          overall_accuracy: 1,
          domains: [{
            domain: "working_memory",
            trial_count: 4,
            accuracy: 1,
            status: "insufficient_data",
          }],
          task_results: [{
            task_slug: "visual-n-back",
            task_name: "Visual N-Back",
            domain: "working_memory",
            trial_count: 4,
            correct_count: 4,
            accuracy: 1,
            median_reaction_ms: 500,
            completed_at: "2026-07-16T08:00:00Z",
          }],
          brain_health_lite: { score: 81, trend: "stable", disclaimer: "仅供参考" },
        }));
      }
      if (path.endsWith("/progress/brain-age")) {
        return Promise.resolve(jsonResponse({
          estimated_age: 30,
          actual_age: 30,
          difference: 0,
          score: 50,
          benchmark: "insufficient_data",
          disclaimer: "仅供参考",
        }));
      }
      if (path.endsWith("/progress/radar")) {
        return Promise.resolve(jsonResponse([{
          domain: "working_memory",
          domain_name: "working_memory",
          avg_accuracy: 1,
          sample_size: 1,
          status: "sufficient",
        }]));
      }
      if (path.endsWith("/progress/trends")) {
        return Promise.resolve(jsonResponse({
          weekly_trend: "insufficient_data",
          monthly_trend: "insufficient_data",
          best_domain: null,
          weakest_domain: null,
          disclaimer: "数据不足，无法分析趋势。",
        }));
      }
      throw new Error(`Unexpected request: ${path}`);
    });
    globalThis.fetch = fetchMock;
    const pinia = setAuthenticatedSession();

    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });
    await flushPromises();

    expect(wrapper.text()).toContain("完成会话");
    expect(wrapper.find(".trend-list progress").exists()).toBe(false);
    expect(wrapper.get('[data-testid="trend-empty-working_memory"]').text()).toContain("数据不足");
    expect(trendRow(wrapper, "working_memory").textContent).toContain("4 试次");
    expect(wrapper.get('[data-testid="task-score-history"]').text()).toContain("Visual N-Back");
    expect(
      fetchMock.mock.calls.some(([path]) =>
        /\/progress\/(brain-age|radar|trends)$/.test(String(path)),
      ),
    ).toBe(false);
  });

  it("keeps the latest same-month response when an older user request finishes last", async () => {
    const requestA = deferred<Response>();
    const requestB = deferred<Response>();
    const { fetchMock, calendarRequestCount } = progressFetchWithCalendarResponses([
      requestA.promise,
      requestB.promise,
    ]);
    globalThis.fetch = fetchMock;
    const pinia = setAuthenticatedSession();
    const auth = useAuthStore();
    const { month, date } = currentMonthAndDate();
    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });
    await flushPromises();

    auth.user = authenticatedUser("user-2");
    await flushPromises();
    requestB.resolve(jsonResponse({
      month,
      days: [{ date, completed_task_slugs: ["stroop", "visual-search"], completed_count: 2 }],
    }));
    await flushPromises();
    requestA.resolve(jsonResponse({
      month,
      days: [{ date, completed_task_slugs: ["stroop"], completed_count: 1 }],
    }));
    await flushPromises();

    expect(calendarRequestCount()).toBe(2);
    expect(wrapper.get(`[data-testid="calendar-day-${date}"]`).text()).toContain("完成 2 项");
  });

  it("uses the new bearer token for fresh and switched-login calendar requests", async () => {
    const fallbackFetch = successfulProgressFetch();
    const calendarCalls: DeferredCalendarCall[] = [];
    let loginCount = 0;
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/auth/login")) {
        loginCount += 1;
        const suffix = loginCount === 1 ? "a" : "b";
        return Promise.resolve(jsonResponse({
          user: authenticatedUser(`user-${suffix}`),
          access_token: `token-${suffix}`,
          token_type: "bearer",
        }));
      }
      if (path.includes("/progress/calendar?")) {
        const headers = new Headers(init?.headers);
        const response = deferred<Response>();
        calendarCalls.push({ authorization: headers.get("Authorization"), response });
        return response.promise;
      }
      return fallbackFetch(input);
    });
    globalThis.fetch = fetchMock;
    const pinia = createPinia();
    setActivePinia(pinia);
    const auth = useAuthStore();
    const { month, date } = currentMonthAndDate();
    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });

    await auth.login("a@example.com", "StrongPass1");
    await flushPromises();
    const switchedAt = calendarCalls.length;
    await auth.login("b@example.com", "StrongPass1");
    await flushPromises();
    const freshLoginCalls = calendarCalls.slice(0, switchedAt);
    const switchedLoginCalls = calendarCalls.slice(switchedAt);

    const latestB = switchedLoginCalls[switchedLoginCalls.length - 1]!;
    latestB.response.resolve(jsonResponse({
      month,
      days: [{ date, completed_task_slugs: ["stroop", "visual-search"], completed_count: 2 }],
    }));
    await flushPromises();
    for (const call of switchedLoginCalls.slice(0, -1)) {
      call.response.resolve(jsonResponse({
        month,
        days: [{ date, completed_task_slugs: ["delayed-recall"], completed_count: 1 }],
      }));
    }
    for (const call of freshLoginCalls) {
      call.response.resolve(jsonResponse({
        month,
        days: [{ date, completed_task_slugs: ["stroop"], completed_count: 1 }],
      }));
    }
    await flushPromises();

    expect(freshLoginCalls.length).toBeGreaterThan(0);
    expect(freshLoginCalls.every((call) => call.authorization === "Bearer token-a")).toBe(true);
    expect(switchedLoginCalls.length).toBeGreaterThan(0);
    expect(switchedLoginCalls.every((call) => call.authorization === "Bearer token-b")).toBe(true);
    expect(wrapper.get(`[data-testid="calendar-day-${date}"]`).text()).toContain("完成 2 项");
  });

  it("lets only the latest request update calendar error and loading state", async () => {
    const requestA = deferred<Response>();
    const requestB = deferred<Response>();
    const { fetchMock, calendarRequestCount } = progressFetchWithCalendarResponses([
      requestA.promise,
      requestB.promise,
    ]);
    globalThis.fetch = fetchMock;
    const pinia = setAuthenticatedSession();
    const auth = useAuthStore();
    const { month } = currentMonthAndDate();
    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });
    await flushPromises();

    auth.token = "token-b";
    await flushPromises();
    requestA.reject(new TypeError("stale request failed"));
    await flushPromises();
    const stayedLoadingForRequestB = wrapper.find('[data-testid="calendar-loading"]').exists();
    const showedStaleError = wrapper.find('[data-testid="calendar-api-error"]').exists();
    requestB.resolve(jsonResponse({ month, days: [] }));
    await flushPromises();

    expect(calendarRequestCount()).toBe(2);
    expect(stayedLoadingForRequestB).toBe(true);
    expect(showedStaleError).toBe(false);
    expect(wrapper.find('[data-testid="monthly-training-calendar"]').exists()).toBe(true);
  });

  it("invalidates an in-flight calendar request and clears loading immediately on logout", async () => {
    const requestA = deferred<Response>();
    const { fetchMock } = progressFetchWithCalendarResponses([requestA.promise]);
    globalThis.fetch = fetchMock;
    const pinia = setAuthenticatedSession();
    const auth = useAuthStore();
    const { month, date } = currentMonthAndDate();
    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });
    await flushPromises();

    auth.token = null;
    auth.user = null;
    await flushPromises();
    const showedGuestCalendarImmediately = wrapper.find('[data-testid="monthly-training-calendar"]').exists();
    requestA.resolve(jsonResponse({
      month,
      days: [{ date, completed_task_slugs: ["stroop"], completed_count: 1 }],
    }));
    await flushPromises();

    expect(showedGuestCalendarImmediately).toBe(true);
    expect(wrapper.find('[data-testid="calendar-loading"]').exists()).toBe(false);
    expect(wrapper.get(`[data-testid="calendar-day-${date}"]`).text()).toContain("完成 0 项");
  });

  it("shows a gentle calendar error instead of invented authenticated activity", async () => {
    const fetchMock = successfulProgressFetch();
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      if (String(input).includes("/progress/calendar?")) {
        return Promise.reject(new TypeError("network unavailable"));
      }
      return successfulProgressFetch()(input);
    });
    globalThis.fetch = fetchMock;
    const pinia = setAuthenticatedSession();

    const wrapper = mount(ProgressView, { global: { plugins: [pinia] } });
    await flushPromises();

    expect(wrapper.get('[data-testid="calendar-api-error"]').text()).toContain("暂时无法加载训练月历");
    expect(wrapper.find('[data-testid="monthly-training-calendar"]').exists()).toBe(false);
  });
});
