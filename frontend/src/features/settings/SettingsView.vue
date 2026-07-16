<script setup lang="ts">
import { ref } from "vue";

import { api, ApiError } from "../../shared/api";
import { useAuthStore } from "../../shared/useAuthStore";
import { useTrainingStore } from "../../shared/useTrainingStore";

const auth = useAuthStore();
const store = useTrainingStore();
const currentLocale = ref(localStorage.getItem("braindaily-locale") || "zh-CN");

const mode = ref<"login" | "register">("login");
const email = ref("");
const password = ref("");
const displayName = ref("");
const errorMsg = ref<string | null>(null);
const notice = ref<string | null>(null);
const submitting = ref(false);

const locales = [
  { code: "zh-CN", label: "中文" },
  { code: "en-US", label: "English" },
];

function onToggle(storeSetter: (value: boolean) => void, event: Event) {
  storeSetter((event.target as HTMLInputElement).checked);
}

function setLocale(code: string) {
  currentLocale.value = code;
  localStorage.setItem("braindaily-locale", code);
}

async function submit() {
  errorMsg.value = null;
  submitting.value = true;
  try {
    if (mode.value === "login") {
      await auth.login(email.value, password.value);
    } else {
      await auth.register(email.value, password.value, displayName.value);
    }
    email.value = "";
    password.value = "";
    displayName.value = "";
  } catch (exc) {
    errorMsg.value =
      exc instanceof ApiError ? exc.message : exc instanceof Error ? exc.message : "操作失败，请重试。";
  } finally {
    submitting.value = false;
  }
}

function logout() {
  auth.logout();
  mode.value = "login";
  email.value = "";
  password.value = "";
  displayName.value = "";
  errorMsg.value = null;
  notice.value = null;
}

async function exportData() {
  notice.value = null;
  errorMsg.value = null;
  try {
    const payload = await api.exportData();
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "braindaily-export.json";
    link.click();
    URL.revokeObjectURL(url);
    notice.value = "数据导出已开始。";
  } catch (exc) {
    errorMsg.value = exc instanceof Error ? exc.message : "导出失败，请重试。";
  }
}

async function deleteAccount() {
  if (!window.confirm("确定删除账号？此操作不可恢复，将清除你的云端训练数据。")) {
    return;
  }
  try {
    await api.deleteAccount();
    auth.logout();
    store.resetAll();
    notice.value = "账号已删除。";
  } catch (exc) {
    errorMsg.value = exc instanceof Error ? exc.message : "删除失败，请重试。";
  }
}
</script>

<template>
  <section class="view-stack">
    <header class="page-header">
      <div>
        <p class="eyebrow">Preference</p>
        <h1>设置</h1>
      </div>
    </header>

    <!-- Language Picker -->
    <section class="settings-panel">
      <h2>语言</h2>
      <div class="locale-picker">
        <button
          v-for="locale in locales"
          :key="locale.code"
          type="button"
          :class="{ active: currentLocale === locale.code }"
          @click="setLocale(locale.code)"
        >
          {{ locale.label }}
        </button>
      </div>
    </section>

    <section class="settings-panel" data-testid="account-panel">
      <div v-if="!auth.isAuthenticated" class="auth-form">
        <div class="auth-mode" role="tablist" aria-label="登录或注册">
          <button
            type="button"
            :class="{ active: mode === 'login' }"
            :aria-selected="mode === 'login'"
            @click="mode = 'login'"
          >
            登录
          </button>
          <button
            type="button"
            :class="{ active: mode === 'register' }"
            :aria-selected="mode === 'register'"
            @click="mode = 'register'"
          >
            注册
          </button>
        </div>
        <form @submit.prevent="submit">
          <label>
            邮箱
            <input v-model="email" type="email" required data-testid="auth-email" autocomplete="email" />
          </label>
          <label>
            密码（至少 8 位）
            <input v-model="password" type="password" required minlength="8" data-testid="auth-password" autocomplete="current-password" />
          </label>
          <label v-if="mode === 'register'">
            显示名
            <input v-model="displayName" type="text" data-testid="auth-display-name" />
          </label>
          <p v-if="errorMsg" class="schulte-feedback" data-testid="auth-error" aria-live="polite">
            {{ errorMsg }}
          </p>
          <button class="primary-action" type="submit" :disabled="submitting" data-testid="auth-submit">
            {{ mode === "login" ? "登录" : "注册并登录" }}
          </button>
        </form>
        <p class="auth-hint">登录后训练数据会同步到云端并可跨设备查看；不登录则使用本机数据。</p>
      </div>
      <div v-else class="auth-form">
        <p>已登录：<strong data-testid="auth-user-email">{{ auth.user?.email }}</strong></p>
        <button class="secondary-action" type="button" data-testid="auth-logout" @click="logout">
          退出登录
        </button>
      </div>
    </section>

    <section v-if="auth.isAuthenticated" class="settings-panel" data-testid="privacy-panel">
      <h2>数据与隐私</h2>
      <p v-if="notice" class="auth-hint" data-testid="privacy-notice" aria-live="polite">{{ notice }}</p>
      <p v-if="errorMsg" class="schulte-feedback" data-testid="auth-error" aria-live="polite">{{ errorMsg }}</p>
      <div class="toggle-row">
        <span>
          <strong>导出我的数据</strong>
          <small>下载你的训练汇总（JSON），可离线保存。</small>
        </span>
        <button class="secondary-action" data-testid="export-data" type="button" @click="exportData">
          导出
        </button>
      </div>
      <div class="toggle-row">
        <span>
          <strong>删除账号</strong>
          <small>永久删除账号与云端训练数据，不可恢复。</small>
        </span>
        <button class="secondary-action danger" data-testid="delete-account" type="button" @click="deleteAccount">
          删除账号
        </button>
      </div>
    </section>

    <section class="settings-panel">
      <label class="toggle-row">
        <span>
          <strong>轻量训练</strong>
          <small>约 8-10 分钟，适合疲劳或时间不足时</small>
        </span>
        <input
          data-testid="light-mode-toggle"
          type="checkbox"
          :checked="store.lightMode"
          @change="onToggle(store.setLightMode, $event)"
        />
      </label>
      <label class="toggle-row">
        <span>
          <strong>减少动画</strong>
          <small>训练反馈不依赖快速动效，并跟随系统的减少动画偏好</small>
        </span>
        <input
          data-testid="reduced-motion-toggle"
          type="checkbox"
          :checked="store.reducedMotion"
          @change="onToggle(store.setReducedMotion, $event)"
        />
      </label>
      <label class="toggle-row">
        <span>
          <strong>声音提示</strong>
          <small>音频任务保留视觉替代方案</small>
        </span>
        <input
          data-testid="sound-toggle"
          type="checkbox"
          :checked="store.soundEnabled"
          @change="onToggle(store.setSoundEnabled, $event)"
        />
      </label>
    </section>

    <section class="settings-panel">
      <div class="toggle-row">
        <span>
          <strong>清除本地数据</strong>
          <small>清空本机保存的今日进度与偏好（仅影响本浏览器）</small>
        </span>
        <button
          class="secondary-action danger"
          data-testid="reset-local-data"
          type="button"
          @click="store.resetAll()"
        >
          清除
        </button>
      </div>
    </section>
  </section>
</template>

<style scoped>
.locale-picker {
  display: flex;
  gap: 8px;
  margin-top: 8px;
}

.locale-picker button {
  padding: 8px 16px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #f4f6f2;
  cursor: pointer;
  font-weight: 500;
}

.locale-picker button.active {
  background: var(--primary);
  color: white;
  border-color: var(--primary);
}
</style>
