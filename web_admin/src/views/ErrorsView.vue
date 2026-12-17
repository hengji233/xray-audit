<template>
  <div>
    <h1 class="page-title">错误日志</h1>
    <el-card class="page-card">
      <el-alert v-if="queryError" :title="queryError" type="error" :closable="false" show-icon />
      <div class="toolbar">
        <AuditTimeRange v-model="timeRange" v-model:preset="draftHours" :use-utc="ui.useUtc" @editing="datePickerOpen = $event" />
        <el-input v-model="filters.keyword" placeholder="关键词" clearable style="width: 220px" />
        <el-button type="primary" :loading="loading" @click="search">查询</el-button>
      </div>
      <div v-if="showFilters" id="error-filters" class="toolbar advanced-filters">
        <el-select v-model="filters.level" placeholder="级别" clearable style="width: 120px">
          <el-option label="错误" value="error" />
          <el-option label="警告" value="warning" />
          <el-option label="信息" value="info" />
          <el-option label="调试" value="debug" />
          <el-option label="未知" value="unknown" />
        </el-select>
        <el-input v-model="filters.category" placeholder="类别" clearable style="width: 180px" />
        <el-switch v-model="filters.includeNoise" inline-prompt active-text="噪声" inactive-text="隐藏噪声" />
      </div>

      <div class="toolbar">
        <el-button :aria-expanded="showFilters" aria-controls="error-filters" @click="showFilters = !showFilters">
          {{ showFilters ? "收起筛选" : "更多筛选" }}{{ advancedFilterCount ? ` (${advancedFilterCount})` : "" }}
        </el-button>
        <el-button @click="resetFilters">重置</el-button>
        <el-button :disabled="loading || !loadedPage || !rows.length" @click="exportCsv">导出 CSV</el-button>
        <el-switch v-model="autoRefresh" inline-prompt active-text="每 15 秒刷新" inactive-text="手动刷新" />
        <span v-if="autoRefresh && page > 1" class="pagination-note">查看后续页时暂停自动刷新</span>
      </div>

      <div class="metric-grid">
        <div class="metric-item">
          <div class="metric-label">总数</div>
          <div class="metric-value">{{ summary.total }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">错误</div>
          <div class="metric-value">{{ summary.error_count }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">警告</div>
          <div class="metric-value">{{ summary.warning_count }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">信息</div>
          <div class="metric-value">{{ summary.info_count }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">噪声</div>
          <div class="metric-value">{{ summary.noise_count }}</div>
        </div>
      </div>

      <div class="section-gap">
        <el-table :data="rows" v-loading="loading" size="small" max-height="clamp(200px, calc(100dvh - 440px), 510px)" class="audit-table">
          <el-table-column type="expand" width="36">
            <template #default="{ row }">
              <dl class="row-details">
                <div><dt>消息</dt><dd>{{ row.message }}</dd></div>
                <div><dt>组件</dt><dd>{{ row.component || "—" }}</dd></div>
                <div><dt>来源</dt><dd>{{ row.src || "—" }}</dd></div>
                <div><dt>目标</dt><dd>{{ row.dest_raw || "—" }}</dd></div>
                <div><dt>会话</dt><dd>{{ row.session_id ?? "—" }}</dd></div>
                <div><dt>噪声</dt><dd>{{ row.is_noise ? "是" : "否" }}</dd></div>
                <div><dt>节点</dt><dd>{{ row.node_id || "—" }}</dd></div>
              </dl>
            </template>
          </el-table-column>
          <el-table-column label="时间" width="158" class-name="numeric">
            <template #default="{ row }">{{ formatDateTime(row.event_time, ui.useUtc) }}</template>
          </el-table-column>
          <el-table-column label="级别" width="94">
            <template #default="{ row }">
              <el-tag :type="levelTagType(row.level)" size="small" effect="plain">{{ eventLabel(row.level) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="category" label="类别" min-width="108" show-overflow-tooltip />
          <el-table-column prop="message" label="消息" min-width="200" show-overflow-tooltip />
        </el-table>
      </div>

      <ResultPagination :total="total" :page="page" :page-size="pageSize"
        @page="onPageChange" @size="onPageSizeChange" />
    </el-card>
    <el-card v-if="summary.top_categories.length" class="page-card section-gap">
      <template #header>错误类别</template>
      <v-chart :option="categoryChartOption" style="height: 260px" autoresize />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import AuditTimeRange from "@/components/AuditTimeRange.vue";
import ResultPagination from "@/components/ResultPagination.vue";
import { eventLabel } from "@/utils/labels";
import { apiErrorMessage } from "@/api/client";
import { computed, onMounted, onUnmounted, reactive, ref, watch } from "vue";
import { use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { BarChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import VChart from "vue-echarts";
import { ElMessage } from "element-plus";
import { fetchErrorSummary, queryErrors } from "@/api/audit";
import { useUiStore } from "@/stores/ui";
import type { ErrorEventRow, ErrorSummary } from "@/types";
import {
  formatDateTime,
  getRangeIso,
  isValidRange,
} from "@/utils/time";

use([CanvasRenderer, BarChart, GridComponent, TooltipComponent]);

const ui = useUiStore();
const timeRange = ref<[string, string]>(getRangeIso(1));
const draftHours = ref<number | undefined>(1);

const filters = reactive({
  level: "",
  category: "",
  keyword: "",
  includeNoise: false,
});

const rows = ref<ErrorEventRow[]>([]);
const emptySummary = (): ErrorSummary => ({
  window: "1h",
  total: 0,
  error_count: 0,
  warning_count: 0,
  info_count: 0,
  noise_count: 0,
  top_categories: [],
});
const summary = ref(emptySummary());
const loading = ref(false);
const autoRefresh = ref(false);
const total = ref(0);
const page = ref(1);
const pageSize = ref(50);
let timer: number | undefined;
let requestId = 0;
const datePickerOpen = ref(false);
const loadedPage = ref<number>();
const queryError = ref("");
let submittedRange = timeRange.value;
let submittedFilters = { ...filters };
const showFilters = ref(false);
const advancedFilterCount = computed(() => Number(Boolean(filters.level)) + Number(Boolean(filters.category)) + Number(filters.includeNoise));
let appliedHours: number | undefined = 1;

const categoryChartOption = computed(() => ({
  backgroundColor: "transparent",
  tooltip: { trigger: "axis" },
  grid: { left: 12, right: 20, top: 20, bottom: 16, containLabel: true },
  xAxis: {
    type: "value",
    axisLabel: { color: "#476275" },
  },
  yAxis: {
    type: "category",
    data: summary.value.top_categories.map((x) => x.category || "未知"),
    axisLabel: { color: "#29485c", width: 220, overflow: "truncate" },
  },
  series: [
    {
      name: "匹配条数",
      type: "bar",
      data: summary.value.top_categories.map((x) => x.hits),
      itemStyle: {
        color: "#d97706",
        borderRadius: [0, 7, 7, 0],
      },
      barWidth: 14,
    },
  ],
}));

async function loadData(alignRangeToNow = false) {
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
    const criteria = {
      from,
      to,
      level: submittedFilters.level || undefined,
      category: submittedFilters.category || undefined,
      keyword: submittedFilters.keyword || undefined,
      include_noise: submittedFilters.includeNoise,
    };
    const [queryData, summaryData] = await Promise.all([
      queryErrors({ ...criteria, page: requestedPage, page_size: pageSize.value }),
      fetchErrorSummary(criteria),
    ]);
    if (id !== requestId) return;
    const lastPage = Math.max(1, Math.ceil(queryData.total / pageSize.value));
    if (page.value > lastPage) {
      page.value = lastPage;
      void loadData();
      return;
    }
    loadedPage.value = requestedPage;
    rows.value = queryData.items;
    total.value = queryData.total;
    summary.value = summaryData;
  } catch (error) {
    if (id === requestId) {
      queryError.value = apiErrorMessage(error, "查询错误日志失败");
      rows.value = [];
      total.value = 0;
      page.value = 1;
      summary.value = emptySummary();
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
  loadData();
}

function resetFilters() {
  timeRange.value = getRangeIso(1);
  draftHours.value = 1;
  filters.level = "";
  filters.category = "";
  filters.keyword = "";
  filters.includeNoise = false;
  pageSize.value = 50;
  search();
}

function onPageChange(nextPage: number) {
  if (nextPage === page.value) return;
  page.value = nextPage;
  loadData();
}

function onPageSizeChange(nextSize: number) {
  if (nextSize === pageSize.value) return;
  pageSize.value = nextSize;
  page.value = 1;
  loadData();
}

function levelTagType(level: string): "danger" | "warning" | "info" | "" {
  const value = level.toLowerCase();
  if (value === "error") {
    return "danger";
  }
  if (value === "warning") {
    return "warning";
  }
  if (value === "info") {
    return "info";
  }
  return "";
}

function exportCsv() {
  if (loading.value || !loadedPage.value || !rows.value.length) return;
  const columns = [
    "event_time",
    "level",
    "category",
    "component",
    "message",
    "src",
    "dest_raw",
    "session_id",
    "is_noise",
    "node_id",
  ];
  const csvLines = [columns.join(",")];
  for (const row of rows.value) {
    const values = columns.map((key) => {
      const value = (row as Record<string, unknown>)[key];
      const text = value === undefined || value === null ? "" : String(value);
      return `"${text.replace(/"/g, "\"\"")}"`;
    });
    csvLines.push(values.join(","));
  }
  const blob = new Blob([csvLines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `xray-errors-page-${loadedPage.value}.csv`;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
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
    loadData(true);
  }, 15000);
}

watch(autoRefresh, (enabled) => {
  if (enabled) {
    loadData(true);
    startAutoRefresh();
  } else {
    stopAutoRefresh();
  }
});

onMounted(() => {
  loadData();
  if (autoRefresh.value) {
    startAutoRefresh();
  }
});

onUnmounted(() => {
  requestId++;
  stopAutoRefresh();
});
</script>
