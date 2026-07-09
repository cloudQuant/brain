import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api, ApiError, getAuthToken, setAuthToken } from "./api";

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
});
