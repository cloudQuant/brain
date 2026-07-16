<script setup lang="ts">
import { onMounted, ref } from "vue";

import { useReminderStore } from "./useReminderStore";

const reminder = useReminderStore();

const enabled = ref(false);
const preferredTime = ref("09:00");
const daysOfWeek = ref([1, 2, 3, 4, 5, 6, 7]);
const messageTemplate = ref("该训练大脑啦！💪");
const soundEnabled = ref(true);

const dayNames = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];

function toggleDay(day: number) {
  daysOfWeek.value = daysOfWeek.value.includes(day)
    ? daysOfWeek.value.filter((d) => d !== day)
    : [...daysOfWeek.value, day];
}

async function save() {
  await reminder.updatePreference({
    enabled: enabled.value,
    preferred_time: preferredTime.value,
    days_of_week: daysOfWeek.value,
    message_template: messageTemplate.value,
    sound_enabled: soundEnabled.value,
  });
}

onMounted(() => {
  reminder.loadPreference().then(() => {
    if (reminder.preference) {
      enabled.value = reminder.preference.enabled;
      preferredTime.value = reminder.preference.preferred_time;
      daysOfWeek.value = reminder.preference.days_of_week;
      messageTemplate.value = reminder.preference.message_template;
      soundEnabled.value = reminder.preference.sound_enabled;
    }
  });
});
</script>

<template>
  <section class="reminder-view" data-testid="reminder-view">
    <h2>🔔 训练提醒</h2>

    <div class="reminder-form">
      <label class="toggle-row">
        <span>启用每日提醒</span>
        <input type="checkbox" v-model="enabled" />
      </label>

      <div v-if="enabled" class="fields">
        <div class="field-group">
          <label>提醒时间</label>
          <input v-model="preferredTime" type="time" />
        </div>

        <div class="field-group">
          <label>提醒天数</label>
          <div class="day-picker">
            <button
              v-for="(day, idx) in dayNames"
              :key="idx"
              type="button"
              :class="{ active: daysOfWeek.includes(idx + 1) }"
              @click="toggleDay(idx + 1)"
            >
              {{ day }}
            </button>
          </div>
        </div>

        <div class="field-group">
          <label>消息模板</label>
          <input v-model="messageTemplate" type="text" />
        </div>

        <label class="toggle-row">
          <span>提醒声音</span>
          <input type="checkbox" v-model="soundEnabled" />
        </label>
      </div>

      <button class="primary-action" @click="save" :disabled="!enabled">保存设置</button>
    </div>

    <p v-if="reminder.error" class="error-msg" data-testid="reminder-error">{{ reminder.error }}</p>
  </section>
</template>

<style scoped>
.reminder-view {
  max-width: 600px;
  margin: 0 auto;
  padding: 2rem;
}

.fields {
  margin-top: 1rem;
  padding: 1rem;
  background-color: #f8f9fa;
  border-radius: 8px;
}

.day-picker {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.5rem;
}

.day-picker button {
  background: none;
  border: 1px solid #dee2e6;
  border-radius: 8px;
  padding: 0.5rem 1rem;
  cursor: pointer;
}

.day-picker button.active {
  background-color: #4caf50;
  color: white;
  border-color: #4caf50;
}

.error-msg {
  color: #dc3545;
  margin-top: 1rem;
  text-align: center;
}
</style>
