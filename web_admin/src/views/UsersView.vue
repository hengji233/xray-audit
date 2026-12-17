<template>
  <div>
    <h1 class="page-title">用户</h1>
    <el-card class="page-card">
      <el-alert v-if="queryError" :title="queryError" type="error" :closable="false" show-icon />
      <div class="toolbar">
        <AuditTimeRange v-model="timeRange" v-model:preset="draftHours" :use-utc="ui.useUtc" />
        <el-button type="primary" :loading="loading" @click="search">查询</el-button>
      </div>

      <el-table :data="rows" v-loading="loading" size="small" max-height="var(--audit-table-max-height)" class="audit-table">
        <el-table-column label="用户" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            <RouterLink class="user-link" :to="{ name: 'user-detail', params: { email: row.user_email }, query: loadedQuery }">
              {{ row.user_email }}
            </RouterLink>
          </template>
        </el-table-column>
        <el-table-column prop="count" label="访问次数" width="90" align="right" class-name="numeric" />
        <el-table-column prop="unique_dest_host_count" label="独立域名" width="132" align="right" class-name="numeric" />
        <el-table-column label="最后访问" min-width="158">
          <template #default="{ row }">{{ formatDateTime(row.last_seen, ui.useUtc) }}</template>
        </el-table-column>
      </el-table>

      <ResultPagination :total="total" :page="page" :page-size="pageSize"
        @page="onPageChange" @size="onPageSizeChange" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import AuditTimeRange from "@/components/AuditTimeRange.vue";
import ResultPagination from "@/components/ResultPagination.vue";
import { onMounted, onUnmounted, ref } from "vue";
import { apiErrorMessage } from "@/api/client";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { listUsers } from "@/api/audit";
import { formatDateTime, getRangeIso, isValidRange, rangeFromQuery } from "@/utils/time";
import type { UserSummary } from "@/types";
import { useUiStore } from "@/stores/ui";

const ui = useUiStore();
const route = useRoute();
const router = useRouter();
const restoredRange = rangeFromQuery(route.query.from, route.query.to);
const timeRange = ref<[string, string]>(restoredRange ?? getRangeIso(24));
const draftHours = ref<number | undefined>(restoredRange ? undefined : 24);
const rows = ref<UserSummary[]>([]);
const loading = ref(false);
const queryError = ref("");
const total = ref(0);
const restoredPage = Number(route.query.page);
const restoredSize = Number(route.query.size);
const page = ref(restoredRange && Number.isSafeInteger(restoredPage) && restoredPage > 0 ? restoredPage : 1);
const pageSize = ref(restoredRange && [20, 50, 100, 200].includes(restoredSize) ? restoredSize : 50);

const loadedQuery = ref<{ from: string; to: string; page: string; size: string }>();
let submittedRange = timeRange.value;
let requestId = 0;

async function fetchRows() {
  const id = ++requestId;
  loading.value = true;
  queryError.value = "";
  try {
    const [from, to] = submittedRange;
    const data = await listUsers({ from, to, page: page.value, page_size: pageSize.value });
    if (id !== requestId) return;
    const lastPage = Math.max(1, Math.ceil(data.total / pageSize.value));
    if (page.value > lastPage) {
      page.value = lastPage;
      void fetchRows();
      return;
    }
    const query = { from, to, page: String(page.value), size: String(pageSize.value) };
    loadedQuery.value = query;
    rows.value = data.items;
    total.value = data.total;
    if (route.path === "/users") void router.replace({ query });
  } catch (error) {
    if (id !== requestId) return;
    rows.value = [];
    total.value = 0;
    page.value = 1;
    queryError.value = apiErrorMessage(error, "查询用户失败");
  } finally {
    if (id === requestId) loading.value = false;
  }
}

function search() {
  if (!isValidRange(timeRange.value)) {
    ElMessage.error("请选择有效的起止时间。开始时间不能晚于结束时间。");
    return;
  }
  submittedRange = [...timeRange.value];
  page.value = 1;
  void fetchRows();
}

function onPageChange(nextPage: number) {
  if (nextPage === page.value) return;
  page.value = nextPage;
  fetchRows();
}

function onPageSizeChange(nextSize: number) {
  if (nextSize === pageSize.value) return;
  pageSize.value = nextSize;
  page.value = 1;
  fetchRows();
}

onMounted(() => {
  fetchRows();
});
onUnmounted(() => { requestId++; });
</script>

<style scoped>
.user-link {
  color: #174eae;
  text-underline-offset: 3px;
}
</style>
