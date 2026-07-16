import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { watch } from "vue";

import { api, getAuthToken, setAuthToken } from "./api";
import { useAuthStore } from "./useAuthStore";

vi.mock("./api", async () => {
  const actual = await vi.importActual("./api");
  return {
    ...actual,
    api: {
      register: vi.fn(),
      login: vi.fn(),
      me: vi.fn(),
    },
  };
});

function userDto(email: string) {
  return {
    id: `u_${email}`,
    email,
    display_name: email.split("@")[0],
    birth_year: null,
    preferences: {},
    status: "active",
    created_at: "t",
  };
}

beforeEach(() => {
  localStorage.clear();
  setAuthToken(null);
  setActivePinia(createPinia());
});

afterEach(() => {
  localStorage.clear();
  vi.clearAllMocks();
});

describe("useAuthStore", () => {
  it("starts unauthenticated with no token", () => {
    const store = useAuthStore();
    expect(store.isAuthenticated).toBe(false);
    expect(store.user).toBeNull();
  });

  it("register stores the token and user and mirrors it to localStorage", async () => {
    vi.mocked(api.register).mockResolvedValue({
      user: userDto("a@b.com"),
      access_token: "tok1",
      token_type: "bearer",
    });

    const store = useAuthStore();
    await store.register("a@b.com", "StrongPass1");

    expect(store.isAuthenticated).toBe(true);
    expect(store.user?.email).toBe("a@b.com");
    expect(localStorage.getItem("braindaily:auth:v1")).toBe("tok1");
  });

  it("login stores the session", async () => {
    vi.mocked(api.login).mockResolvedValue({
      user: userDto("c@d.com"),
      access_token: "tok2",
      token_type: "bearer",
    });

    const store = useAuthStore();
    await store.login("c@d.com", "StrongPass1");

    expect(store.token).toBe("tok2");
  });

  it("publishes the API token before the reactive login token", async () => {
    vi.mocked(api.login).mockResolvedValue({
      user: userDto("ordered@login.test"),
      access_token: "ordered-token",
      token_type: "bearer",
    });
    const store = useAuthStore();
    const apiTokensObservedByTokenWatch: Array<string | null> = [];
    const stop = watch(
      () => store.token,
      (token) => {
        if (token === "ordered-token") {
          apiTokensObservedByTokenWatch.push(getAuthToken());
        }
      },
      { flush: "sync" },
    );

    await store.login("ordered@login.test", "StrongPass1");
    stop();

    expect(apiTokensObservedByTokenWatch).toEqual(["ordered-token"]);
  });

  it("logout clears token, user, and localStorage", async () => {
    vi.mocked(api.login).mockResolvedValue({
      user: userDto("e@f.com"),
      access_token: "tok3",
      token_type: "bearer",
    });
    const store = useAuthStore();
    await store.login("e@f.com", "StrongPass1");
    store.logout();

    expect(store.isAuthenticated).toBe(false);
    expect(store.user).toBeNull();
    expect(localStorage.getItem("braindaily:auth:v1")).toBeNull();
  });

  it("clears the API token before publishing the reactive logout state", async () => {
    vi.mocked(api.login).mockResolvedValue({
      user: userDto("ordered@logout.test"),
      access_token: "logout-token",
      token_type: "bearer",
    });
    const store = useAuthStore();
    await store.login("ordered@logout.test", "StrongPass1");
    const apiTokensObservedByTokenWatch: Array<string | null> = [];
    const stop = watch(
      () => store.token,
      (token) => {
        if (token === null) {
          apiTokensObservedByTokenWatch.push(getAuthToken());
        }
      },
      { flush: "sync" },
    );

    store.logout();
    stop();

    expect(apiTokensObservedByTokenWatch).toEqual([null]);
  });
});
