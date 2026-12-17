<template>
  <div class="range-control" role="group" :aria-label="useUtc ? '时间范围（UTC）' : '时间范围（本地时间）'"
    @focusin="emit('editing', true)" @focusout="onFocusOut">
    <label>
      <span>开始时间 <small>{{ useUtc ? "UTC" : "本地" }}</small></span>
      <input type="datetime-local" step="1" :value="from" @change="changeBoundary(0, $event)" />
    </label>
    <label>
      <span>结束时间 <small>{{ useUtc ? "UTC" : "本地" }}</small></span>
      <input type="datetime-local" step="1" :value="to" @change="changeBoundary(1, $event)" />
    </label>
    <label>
      <span>快捷范围</span>
      <select :value="preset ?? ''" @change="changePreset">
        <option value="">自定义</option>
        <option value="0.25">最近 15 分钟</option>
        <option value="1">最近 1 小时</option>
        <option value="24">最近 24 小时</option>
        <option value="168">最近 7 天</option>
      </select>
    </label>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { getRangeIso, getPickerInputValue, parsePickerInput } from "@/utils/time";

const props = defineProps<{ modelValue: [string, string]; useUtc: boolean; preset?: number }>();
const emit = defineEmits<{
  "update:modelValue": [value: [string, string]];
  "update:preset": [value: number | undefined];
  editing: [value: boolean];
}>();

const from = computed(() => getPickerInputValue(props.modelValue[0], props.useUtc));
const to = computed(() => getPickerInputValue(props.modelValue[1], props.useUtc));

function changeBoundary(index: 0 | 1, event: Event) {
  const input = event.target as HTMLInputElement;
  const previous = index === 0 ? from.value : to.value;
  if (input.value === previous) return;
  const range: [string, string] = [...props.modelValue];
  range[index] = parsePickerInput(input.value, props.useUtc);
  emit("update:modelValue", range);
  emit("update:preset", undefined);
}

function changePreset(event: Event) {
  const hours = Number((event.target as HTMLSelectElement).value);
  if (hours > 0) emit("update:modelValue", getRangeIso(hours));
  emit("update:preset", hours || undefined);
}

function onFocusOut(event: FocusEvent) {
  if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null)) {
    emit("editing", false);
  }
}
</script>

<style scoped>
.range-control {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  max-width: 100%;
}

.range-control label {
  display: grid;
  gap: 4px;
  min-width: 0;
  max-width: 100%;
  color: var(--text-sub);
  font-size: 12px;
}

.range-control small {
  margin-left: 3px;
  font-size: inherit;
}

.range-control input,
.range-control select {
  min-width: 0;
  max-width: 100%;
  height: 32px;
  padding: 0 7px;
  border: 1px solid #d6dde7;
  border-radius: 4px;
  background: #fff;
  color: var(--text-main);
  font: inherit;
}
</style>
