import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api, apiProgress, ApiError, getAuthToken, setAuthToken } from "./api";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  setAuthToken(null);
});

afterEach(() => {
  vi.unstubAllGlobals();
  setAuthToken(null);
});

describe("api client", () => {
  it("unwraps the data envelope on success", async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { data: [{ slug: "stroop" }] }));

    const tasks = await api.tasks();

    expect(tasks).toEqual([{ slug: "stroop" }]);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/tasks",
      expect.objectContaining({ method: "GET" }),
    );
  });

  it("attaches the bearer token when set", async () => {
    setAuthToken("abc123");
    fetchMock.mockResolvedValue(jsonResponse(200, { data: { id: "u1" } }));

    await api.me();

    const [, init] = fetchMock.mock.calls[0]!;
    const headers = (init as RequestInit).headers as Headers;
    expect(headers).toBeInstanceOf(Headers);
    expect(headers.get("Authorization")).toBe("Bearer abc123");
  });

  it("posts JSON body with content-type", async () => {
    fetchMock.mockResolvedValue(jsonResponse(201, { data: { id: "s1", status: "active" } }));

    await api.createSession("plan_1");

    const [, init] = fetchMock.mock.calls[0]!;
    expect((init as RequestInit).method).toBe("POST");
    expect((init as RequestInit).body).toBe(JSON.stringify({ daily_plan_id: "plan_1" }));
    expect(((init as RequestInit).headers as Headers).get("Content-Type")).toBe("application/json");
  });

  it("replaces today's unstarted plan with the selected task slugs", async () => {
    const plan = {
      id: "plan_1",
      user_id: "u1",
      plan_date: "2026-07-16",
      status: "ready",
      estimated_minutes: 5,
      items: [
        {
          id: "item_1",
          sequence: 1,
          task_slug: "stroop",
          task_version: "1.0.0",
          domain: "attention_control",
          estimated_minutes: 2,
          config: {},
        },
      ],
    };
    fetchMock.mockResolvedValue(jsonResponse(200, { data: plan }));

    await expect(api.updateTodayPlanSelection(["stroop"])).resolves.toEqual(plan);

    const [path, init] = fetchMock.mock.calls[0]!;
    expect(path).toBe("/api/v1/daily-plans/today");
    expect((init as RequestInit).method).toBe("PUT");
    expect((init as RequestInit).body).toBe(JSON.stringify({ selected_task_slugs: ["stroop"] }));
  });

  it("throws ApiError with the envelope code on failure", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(401, { error: { code: "invalid_credentials", message: "bad" } }),
    );

    const promise = api.login("x@y.com", "wrong");
    await expect(promise).rejects.toMatchObject({
      code: "invalid_credentials",
      status: 401,
      message: "bad",
    });
    await expect(promise).rejects.toBeInstanceOf(ApiError);
  });

  it("translates a network failure into a network_error ApiError", async () => {
    fetchMock.mockRejectedValue(new TypeError("failed to fetch"));

    await expect(api.tasks()).rejects.toMatchObject({ code: "network_error", status: 0 });
  });

  it("register returns the auth response", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(201, { data: { user: { id: "u1" }, access_token: "tok", token_type: "bearer" } }),
    );

    const result = await api.register({ email: "a@b.com", password: "StrongPass1" });

    expect(result.access_token).toBe("tok");
    expect(getAuthToken()).toBeNull(); // register does not set the token itself
  });

  it("interruptSession PATCHes status=interrupted", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(200, { data: { id: "s1", status: "interrupted", task_runs: [] } }),
    );

    const result = await api.interruptSession("s1");

    const [, init] = fetchMock.mock.calls[0]!;
    expect((init as RequestInit).method).toBe("PATCH");
    expect((init as RequestInit).body).toBe(JSON.stringify({ status: "interrupted" }));
    expect(result.status).toBe("interrupted");
  });

  it("completeTaskRun POSTs to the task-run complete endpoint", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(200, { data: { id: "r1", task_slug: "stroop", completed_at: "t" } }),
    );

    const result = await api.completeTaskRun("s1", "r1");

    const [path, init] = fetchMock.mock.calls[0]!;
    expect(path).toBe("/api/v1/sessions/s1/task-runs/r1/complete");
    expect((init as RequestInit).method).toBe("POST");
    expect(result.completed_at).toBe("t");
  });

  it("resumableSession unwraps the session on 200", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(200, { data: { id: "s1", status: "active", task_runs: [] } }),
    );

    const result = await api.resumableSession("plan_1");

    expect(result?.id).toBe("s1");
    expect(fetchMock.mock.calls[0]![0]).toBe("/api/v1/sessions/resumable?daily_plan_id=plan_1");
  });

  it("resumableSession returns null on 404 (no resumable session)", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(404, { error: { code: "no_resumable_session", message: "none" } }),
    );

    const result = await api.resumableSession("plan_1");

    expect(result).toBeNull();
  });

  it("resumableSession rethrows non-404 errors", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(500, { error: { code: "http_error", message: "boom" } }),
    );

    await expect(api.resumableSession("plan_1")).rejects.toMatchObject({
      code: "http_error",
      status: 500,
    });
  });

  it("loads a full calendar DTO with encoded browser timezone and UTC offset", async () => {
    const calendar = {
      month: "2024-02",
      days: [
        {
          date: "2024-02-29",
          completed_task_slugs: ["stroop", "visual-search"],
          completed_count: 2,
        },
      ],
    };
    fetchMock.mockResolvedValue(jsonResponse(200, { data: calendar }));

    await expect(apiProgress.getCalendar("2024-02", "Asia/Shanghai", -480)).resolves.toEqual(calendar);

    expect(fetchMock.mock.calls[0]![0]).toBe(
      "/api/v1/progress/calendar?month=2024-02&timezone=Asia%2FShanghai&utc_offset_minutes=-480",
    );
  });
});
