<template>
  <div>
    <h1 class="page-title">系统</h1>
    <el-card class="page-card">
      <div class="toolbar">
        <el-button type="primary" :loading="loading" @click="reload">刷新</el-button>
      </div>

      <el-alert v-if="data?.database_error" :title="translateApiDetail(data.database_error)" type="error" :closable="false" show-icon />
      <div class="metric-grid">
        <div class="metric-item">
          <div class="metric-label">节点</div>
          <div class="metric-value" style="font-size: 20px">{{ data?.node_id || "-" }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">内嵌采集器</div>
          <div class="metric-value" style="font-size: 20px">{{ data?.collector_embedded ? "是" : "否" }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">数据库</div>
          <div class="metric-value" style="font-size: 20px">{{ data ? (data.database_available ? "MySQL 已连接" : "不可用") : "—" }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">最近成功写入</div>
          <div class="metric-value" style="font-size: 20px">
            {{ lastFlush }}
          </div>
        </div>
        <div class="metric-item">
          <div class="metric-label">采集延迟（秒）</div>
          <div class="metric-value" style="font-size: 20px">{{ collectorLag }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">近 5 分钟 API 5xx 次数</div>
          <div class="metric-value" style="font-size: 20px">{{ api5xx5m }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">近 5 分钟 API 5xx 比例</div>
          <div class="metric-value" style="font-size: 20px">{{ api5xxRate5m }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">数据库写入失败次数</div>
          <div class="metric-value" style="font-size: 20px">{{ dbWriteFailTotal }}</div>
        </div>
      </div>

      <div class="section-gap" v-if="(data?.alerts || []).length > 0">
        <el-alert
          v-for="alert in data?.alerts || []"
          :key="`${alert.code}:${alert.message}`"
          :title="translateApiDetail(alert.message)"
          :type="alert.severity === 'critical' ? 'error' : 'warning'"
          show-icon
          :closable="false"
          style="margin-bottom: 8px"
        />
      </div>

      <details class="section-gap">
        <summary>原始诊断数据</summary>
        <el-input
          type="textarea"
          :rows="20"
          :model-value="prettyJson"
          readonly
          style="font-family: Consolas, monospace"
        />
      </details>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { apiErrorMessage, translateApiDetail } from "@/api/client";
import { computed, onMounted, onUnmounted, ref } from "vue";
import { ElMessage } from "element-plus";
import { fetchHealth } from "@/api/audit";
import type { HealthResponse } from "@/types";
import { useUiStore } from "@/stores/ui";
import { formatDateTime } from "@/utils/time";

const ui = useUiStore();
const data = ref<HealthResponse | null>(null);
const loading = ref(false);
let timer: number | undefined;

const lastFlush = computed(() => {
  const value = data.value?.local_stats?.last_flush_time;
  return typeof value === "string" && value ? formatDateTime(value, ui.useUtc) : "—";
});
const prettyJson = computed(() => JSON.stringify(data.value, null, 2));
const collectorLag = computed(() => {
  const value = data.value?.collector_lag_seconds;
  if (value === undefined || value === null) {
    return "-";
  }
  return String(value);
});
const api5xx5m = computed(() => {
  const value = data.value?.api_metrics?.responses_5xx_5m;
  if (value === undefined || value === null) {
    return "-";
  }
  return String(value);
});
const api5xxRate5m = computed(() => {
  const value = data.value?.api_metrics?.error_rate_5xx_5m;
  if (value === undefined || value === null) {
    return "-";
  }
  const percentage = Number(value) * 100;
  if (!Number.isFinite(percentage)) {
    return "-";
  }
  return `${percentage.toFixed(2)}%`;
});
const dbWriteFailTotal = computed(() => {
  const value = data.value?.local_stats?.db_write_fail_total;
  if (value === undefined || value === null) {
    return "-";
  }
  return String(value);
});

async function reload() {
  loading.value = true;
  try {
    data.value = await fetchHealth();
  } catch (error) {
    ElMessage.error("加载系统数据失败");
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  reload();
  timer = window.setInterval(reload, 3000);
});

onUnmounted(() => {
  if (timer) {
    window.clearInterval(timer);
  }
});
</script>
