<template>
  <div>
    <router-link class="user-back" :to="{ path: '/users', query: route.query }">返回用户列表</router-link>
    <h1 class="page-title user-title">{{ email }}</h1>
    <el-card class="page-card">
      <el-alert v-if="queryError" :title="queryError" type="error" :closable="false" show-icon />
      <div class="toolbar">
        <AuditTimeRange v-model="timeRange" v-model:preset="draftHours" :use-utc="ui.useUtc" />
        <el-button type="primary" :loading="loading" @click="search">查询</el-button>
      </div>

      <AccessEventTable :rows="rows" :loading="loading" :use-utc="ui.useUtc" :geo-for-row="geoForRow" />

      <ResultPagination :total="total" :page="page" :page-size="pageSize"
        @page="onPageChange" @size="onPageSizeChange" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import AuditTimeRange from "@/components/AuditTimeRange.vue";
import ResultPagination from "@/components/ResultPagination.vue";
import AccessEventTable from "@/components/AccessEventTable.vue";
import { apiErrorMessage } from "@/api/client";
import { computed, onUnmounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { ElMessage } from "element-plus";
import { geoipBatch, userVisits } from "@/api/audit";
import type { AccessEventRow } from "@/types";
import { useUiStore } from "@/stores/ui";
import { parseSourceIp } from "@/utils/net";
import { getRangeIso, isValidRange, rangeFromQuery } from "@/utils/time";

const route = useRoute();
const ui = useUiStore();
const email = computed(() => String(route.params.email || ""));
const timeRange = ref<[string, string]>(getRangeIso(24));
const draftHours = ref<number | undefined>(24);
const rows = ref<AccessEventRow[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(50);
const loading = ref(false);
const queryError = ref("");
const geoMap = ref<Record<string, string>>({});

let requestId = 0;
let submittedRange = timeRange.value;

function search() {
  if (!isValidRange(timeRange.value)) {
    ElMessage.error("请选择有效的起止时间。开始时间不能晚于结束时间。");
    return;
  }
  submittedRange = [...timeRange.value];
  page.value = 1;
  void fetchRows();
}

async function fetchRows() {
  if (!email.value) {
    return;
  }
  const id = ++requestId;
  loading.value = true;
  queryError.value = "";
  try {
    const [from, to] = submittedRange;
    const data = await userVisits(email.value, {
      from,
      to,
      page: page.value,
      page_size: pageSize.value,
    });
    if (id !== requestId) return;
    const lastPage = Math.max(1, Math.ceil(data.total / pageSize.value));
    if (page.value > lastPage) {
      page.value = lastPage;
      void fetchRows();
      return;
    }
    rows.value = data.items;
    geoMap.value = {};
    total.value = data.total;
    void hydrateGeo(data.items, id);
  } catch (error) {
    if (id === requestId) {
      rows.value = [];
      total.value = 0;
      page.value = 1;
      queryError.value = apiErrorMessage(error, "查询用户访问记录失败");
    }
  } finally {
    if (id === requestId) loading.value = false;
  }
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

async function hydrateGeo(items: AccessEventRow[], id: number) {
  const ips = Array.from(new Set(items.map((row) => parseSourceIp(row.src)).filter((v) => Boolean(v))));
  if (ips.length === 0) {
    geoMap.value = {};
    return;
  }
  try {
    const geo = await geoipBatch(ips);
    const mapped: Record<string, string> = {};
    for (const [ip, item] of Object.entries(geo)) {
      mapped[ip] = item.label || item.addr || "未知";
    }
    if (id === requestId) geoMap.value = mapped;
  } catch (error) {
    if (id === requestId) geoMap.value = {};
  }
}

function geoForRow(row: AccessEventRow): string {
  const ip = parseSourceIp(row.src);
  if (!ip) {
    return "-";
  }
  return geoMap.value[ip] || "-";
}

watch([email, () => route.query.from, () => route.query.to], () => {
  const restoredRange = rangeFromQuery(route.query.from, route.query.to);
  timeRange.value = restoredRange ?? getRangeIso(24);
  draftHours.value = restoredRange ? undefined : 24;
  submittedRange = timeRange.value;
  requestId++;
  loading.value = false;
  page.value = 1;
  rows.value = [];
  total.value = 0;
  geoMap.value = {};
  fetchRows();
}, { immediate: true });

onUnmounted(() => {
  requestId++;
});
</script>

<style scoped>
.user-back { display: inline-block; margin-bottom: 8px; color: #174eae; }
.user-title { overflow-wrap: anywhere; }
</style>
