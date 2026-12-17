<template>
  <nav class="result-pagination" aria-label="结果分页">
    <span class="result-total numeric">{{ total.toLocaleString() }} 条结果</span>
    <div class="result-page-controls">
      <el-button size="small" :disabled="page <= 1" @click="emit('page', page - 1)">上一页</el-button>
      <label class="page-label">
        <span>页码</span>
        <input type="text" inputmode="numeric" :value="pageInput" :disabled="pageCount <= 1"
          aria-label="页码" @input="updatePageInput" @change="commitPage" @keydown.enter.prevent="commitPage" />
        <span class="page-count numeric" :title="pageCount.toLocaleString()">/ {{ pageCount.toLocaleString() }}</span>
      </label>
      <el-button size="small" :disabled="page >= pageCount" @click="emit('page', page + 1)">下一页</el-button>
    </div>
    <select :value="pageSize" aria-label="每页条数" @change="changeSize">
      <option v-for="size in sizes" :key="size" :value="size">{{ size }} 条 / 页</option>
    </select>
  </nav>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";

const props = withDefaults(defineProps<{ total: number; page: number; pageSize: number; sizes?: number[] }>(), {
  sizes: () => [20, 50, 100, 200],
});
const emit = defineEmits<{ page: [value: number]; size: [value: number] }>();
const pageCount = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)));
const pageInput = ref(String(props.page));

watch(() => props.page, (page) => { pageInput.value = String(page); });

function updatePageInput(event: Event) {
  pageInput.value = (event.target as HTMLInputElement).value;
}

function commitPage() {
  const input = pageInput.value.trim();
  const next = /^\d+$/.test(input) ? Math.min(pageCount.value, Math.max(1, Number(input))) : props.page;
  pageInput.value = String(next);
  if (next !== props.page) emit("page", next);
}

function changeSize(event: Event) {
  emit("size", Number((event.target as HTMLSelectElement).value));
}
</script>

<style scoped>
.result-page-controls,
.page-label {
  display: flex;
  align-items: center;
  gap: 8px;
}

.result-pagination {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  color: var(--text-sub);
  font-size: 13px;
}

.result-page-controls {
  flex: 0 1 auto;
  min-width: 0;
}

.result-page-controls .el-button {
  margin: 0;
}

.page-label {
  white-space: nowrap;
}

.page-count {
  min-width: 5ch;
}

.page-label input,
.result-pagination select {
  height: 26px;
  border: 1px solid #d6dde7;
  border-radius: 4px;
  background: #fff;
  color: var(--text-main);
  font: inherit;
}

.page-label input {
  width: 5ch;
  text-align: center;
}

.result-pagination select {
  padding: 0 6px;
  justify-self: end;
}

@media (max-width: 580px) {
  .result-pagination {
    grid-template-columns: minmax(0, 1fr) auto;
  }

  .result-page-controls {
    grid-column: 1 / -1;
    grid-row: 2;
  }
}
</style>
