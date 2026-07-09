import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api, setAuthToken } from "./api";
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
});
