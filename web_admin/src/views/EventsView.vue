<template>
  <div>
    <h1 class="page-title">访问事件</h1>
    <el-card class="page-card">
      <el-alert v-if="queryError" :title="queryError" type="error" :closable="false" show-icon />
      <div class="toolbar">
        <AuditTimeRange v-model="timeRange" v-model:preset="draftHours" :use-utc="ui.useUtc" @editing="datePickerOpen = $event" />
        <el-input v-model="filters.email" placeholder="用户标识" clearable style="width: 180px" />
        <el-input v-model="filters.destHost" placeholder="域名包含" clearable style="width: 180px" />
        <el-button type="primary" :loading="loading" @click="search">查询</el-button>
      </div>
      <div v-if="showFilters" id="event-filters" class="toolbar advanced-filters">
        <el-select v-model="filters.status" placeholder="状态" clearable style="width: 120px">
          <el-option label="已接受" value="accepted" />
          <el-option label="已拒绝" value="rejected" />
        </el-select>
        <el-input v-model="filters.detour" placeholder="路由包含" clearable style="width: 180px" />
        <el-select v-model="filters.isDomain" placeholder="目标类型" clearable style="width: 120px">
          <el-option label="域名" :value="true" />
          <el-option label="非域名" :value="false" />
        </el-select>
      </div>
      <div class="toolbar">
        <el-button :aria-expanded="showFilters" aria-controls="event-filters" @click="showFilters = !showFilters">
          {{ showFilters ? "收起筛选" : "更多筛选" }}{{ advancedFilterCount ? ` (${advancedFilterCount})` : "" }}
        </el-button>
        <el-button @click="resetFilters">重置</el-button>
        <el-button :disabled="loading || !loadedPage || !rows.length" @click="exportCsv">导出 CSV</el-button>
        <el-switch v-model="autoRefresh" inline-prompt active-text="每 15 秒刷新" inactive-text="手动刷新" />
        <span v-if="autoRefresh && page > 1" class="pagination-note">查看后续页时暂停自动刷新</span>
      </div>

      <AccessEventTable :rows="rows" :loading="loading" :use-utc="ui.useUtc" :geo-for-row="geoForRow" show-user />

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
import { computed, onMounted, onUnmounted, reactive, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import { geoipBatch, queryEvents } from "@/api/audit";
import type { AccessEventRow } from "@/types";
import { useUiStore } from "@/stores/ui";
import { parseSourceIp } from "@/utils/net";
import { getRangeIso, isValidRange } from "@/utils/time";

const ui = useUiStore();
const timeRange = ref<[string, string]>(getRangeIso(1));
const draftHours = ref<number | undefined>(1);

const filters = reactive({
  email: "",
  destHost: "",
  status: "",
  detour: "",
  isDomain: undefined as boolean | undefined,
});
const rows = ref<AccessEventRow[]>([]);
const loading = ref(false);
const autoRefresh = ref(false);
const total = ref(0);
const page = ref(1);
const pageSize = ref(50);
const geoMap = ref<Record<string, string>>({});
let timer: number | undefined;
let requestId = 0;
const datePickerOpen = ref(false);
const loadedPage = ref<number>();
const queryError = ref("");
let submittedRange = timeRange.value;
let submittedFilters = { ...filters };
const showFilters = ref(false);
const advancedFilterCount = computed(() => Number(Boolean(filters.status)) + Number(Boolean(filters.detour)) + Number(typeof filters.isDomain === "boolean"));
let appliedHours: number | undefined = 1;

async function fetchRows(alignRangeToNow = false) {
  if (alignRangeToNow) {
    if (loading.value || page.value !== 1 || datePickerOpen.value) return;
    if (timeRange.value[0] !== submittedRange[0] || timeRange.value[1] !== submittedRange[1]) return;
    if (appliedHours !== undefined) {
      submittedRange = getRangeIso(appliedHours);
      timeRange.value = [...submittedRange];
    }
  }
  const id = ++requestId;
  loading.value = true;
  queryError.value = "";
  loadedPage.value = undefined;
  const requestedPage = page.value;
  try {
    const [from, to] = submittedRange;
    const data = await queryEvents({
      from,
      to,
      page: requestedPage,
      page_size: pageSize.value,
      email: submittedFilters.email || undefined,
      dest_host: submittedFilters.destHost || undefined,
      status: submittedFilters.status || undefined,
      detour: submittedFilters.detour || undefined,
      is_domain: submittedFilters.isDomain,
    });
    if (id !== requestId) return;
    const lastPage = Math.max(1, Math.ceil(data.total / pageSize.value));
    if (page.value > lastPage) {
      page.value = lastPage;
      void fetchRows();
      return;
    }
    loadedPage.value = requestedPage;
    rows.value = data.items;
    geoMap.value = {};
    total.value = data.total;
    void hydrateGeo(data.items, id);
  } catch (error) {
    if (id === requestId) {
      queryError.value = apiErrorMessage(error, "查询访问事件失败");
      rows.value = [];
      total.value = 0;
      page.value = 1;
    }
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
  submittedFilters = { ...filters };
  appliedHours = draftHours.value;
  page.value = 1;
  fetchRows();
}

function resetFilters() {
  timeRange.value = getRangeIso(1);
  draftHours.value = 1;
  filters.email = "";
  filters.destHost = "";
  filters.status = "";
  filters.detour = "";
  filters.isDomain = undefined;
  search();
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

function exportCsv() {
  if (loading.value || !loadedPage.value || !rows.value.length) return;
  const columns = [
    "event_time",
    "user_email",
    "src",
    "src_geo",
    "dest_host",
    "dest_port",
    "protocol",
    "status",
    "detour",
    "reason",
  ];
  const csvLines = [columns.join(",")];
  for (const row of rows.value) {
    const values = columns.map((key) => {
      const value = (row as Record<string, unknown>)[key];
      const text = key === "src_geo" ? geoForRow(row) : value === undefined || value === null ? "" : String(value);
      return `"${text.replace(/"/g, "\"\"")}"`;
    });
    csvLines.push(values.join(","));
  }
  const blob = new Blob([csvLines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `xray-events-page-${loadedPage.value}.csv`;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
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

function stopAutoRefresh() {
  if (timer) {
    window.clearInterval(timer);
    timer = undefined;
  }
}

function startAutoRefresh() {
  stopAutoRefresh();
  timer = window.setInterval(() => {
    fetchRows(true);
  }, 15000);
}

watch(autoRefresh, (enabled) => {
  if (enabled) {
    fetchRows(true);
    startAutoRefresh();
  } else {
    stopAutoRefresh();
  }
});

onMounted(() => {
  fetchRows();
  if (autoRefresh.value) {
    startAutoRefresh();
  }
});

onUnmounted(() => {
  requestId++;
  stopAutoRefresh();
});
</script>
