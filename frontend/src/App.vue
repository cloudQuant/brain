<script setup lang="ts">
import { ref } from "vue";

import ProgressView from "./features/progress/ProgressView.vue";
import SessionView from "./features/session/SessionView.vue";
import SettingsView from "./features/settings/SettingsView.vue";
import TodayView from "./features/today/TodayView.vue";

type TabId = "today" | "session" | "progress" | "settings";

const activeTab = ref<TabId>("today");

const tabs: Array<{ id: TabId; label: string }> = [
  { id: "today", label: "今日" },
  { id: "session", label: "训练" },
  { id: "progress", label: "趋势" },
  { id: "settings", label: "设置" },
];
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar" aria-label="主导航">
      <div class="brand">
        <span class="brand-mark">B</span>
        <span>BrainDaily</span>
      </div>
      <nav class="nav-tabs">
        <button
          v-for="tab in tabs"
          :key="tab.id"
          class="nav-tab"
          :class="{ active: activeTab === tab.id }"
          type="button"
          @click="activeTab = tab.id"
        >
          {{ tab.label }}
        </button>
      </nav>
    </aside>

    <main class="main-surface">
      <TodayView v-if="activeTab === 'today'" @start="activeTab = 'session'" />
      <SessionView v-else-if="activeTab === 'session'" />
      <ProgressView v-else-if="activeTab === 'progress'" />
      <SettingsView v-else />
    </main>
  </div>
</template>
