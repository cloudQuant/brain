import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { api, setAuthToken, type UserDto } from "./api";

const TOKEN_KEY = "braindaily:auth:v1";

function loadToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

function saveToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // private mode / SSR - degrade silently
  }
}

export const useAuthStore = defineStore("auth", () => {
  const token = ref<string | null>(loadToken());
  const user = ref<UserDto | null>(null);

  if (token.value) {
    setAuthToken(token.value);
  }

  const isAuthenticated = computed(() => token.value !== null);

  function setSession(accessToken: string, userDto: UserDto): void {
    setAuthToken(accessToken);
    token.value = accessToken;
    user.value = userDto;
    saveToken(accessToken);
  }

  async function register(
    email: string,
    password: string,
    displayName = "",
    birthYear: number | null = null,
  ): Promise<void> {
    const result = await api.register({
      email,
      password,
      display_name: displayName,
      birth_year: birthYear,
    });
    setSession(result.access_token, result.user);
  }

  async function login(email: string, password: string): Promise<void> {
    const result = await api.login(email, password);
    setSession(result.access_token, result.user);
  }

  async function fetchMe(): Promise<void> {
    if (!token.value) {
      return;
    }
    user.value = await api.me();
  }

  function logout(): void {
    setAuthToken(null);
    token.value = null;
    user.value = null;
    saveToken(null);
  }

  async function remoteLogout(): Promise<void> {
    if (!token.value) return;
    try {
      await api.logout();
    } catch {
      // Best-effort: server-side revocation failed, client state is still cleared.
    } finally {
      logout();
    }
  }

  return { token, user, isAuthenticated, register, login, fetchMe, logout, remoteLogout };
});
