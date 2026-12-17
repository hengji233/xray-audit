<template>
  <div>
    <h1 class="page-title">概览</h1>
    <el-alert v-if="loadError || health?.database_error" :title="loadError || translateApiDetail(health?.database_error)"
      type="error" :closable="false" show-icon class="overview-status" />
    <el-card class="page-card">
      <div class="toolbar">
        <el-tag v-if="health?.database_available" type="success" effect="plain">MySQL 已连接</el-tag>
        <el-tag v-if="health?.collector_lag_seconds != null" effect="plain">
          采集延迟 {{ health.collector_lag_seconds }} 秒
        </el-tag>
        <el-select v-model="windowValue" style="width: 130px">
          <el-option label="最近 5 分钟" value="5m" />
          <el-option label="最近 15 分钟" value="15m" />
          <el-option label="最近 1 小时" value="1h" />
        </el-select>
        <el-button type="primary" :loading="loading" @click="reload">刷新</el-button>
      </div>

      <div class="metric-grid">
        <div class="metric-item">
          <div class="metric-label">事件总数</div>
          <div class="metric-value">{{ summary?.total_events.toLocaleString() ?? "—" }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">独立用户</div>
          <div class="metric-value">{{ summary?.unique_users.toLocaleString() ?? "—" }}</div>
        </div>
        <div class="metric-item">
          <div class="metric-label">每分钟事件数</div>
          <div class="metric-value">{{ summary?.qpm.toLocaleString() ?? "—" }}</div>
        </div>
      </div>
    </el-card>

    <div class="overview-grid section-gap">
      <el-card class="page-card">
        <template #header>访问域名排行</template>
        <ol v-if="rankedDomains.length" class="domain-ranking">
          <li v-for="entry in rankedDomains" :key="entry.domain">
            <span class="rank-domain" :title="entry.domain">{{ entry.domain }}</span>
            <span class="rank-track" aria-hidden="true">
              <span :style="{ width: `${entry.hits / (rankedDomains[0]?.hits || 1) * 100}%` }"></span>
            </span>
            <span class="rank-count numeric">{{ entry.hits.toLocaleString() }}</span>
          </li>
        </ol>
        <el-empty v-else-if="!loading && !loadError" description="此时间范围内没有域名记录" :image-size="48" />
      </el-card>
      <el-card class="page-card">
        <template #header><div class="overview-heading">活跃用户 <span>最近 30 秒</span></div></template>
        <ul v-if="activeUsers.length" class="active-users">
          <li v-for="user in activeUsers" :key="user.user_email">
            <RouterLink :to="{ name: 'user-detail', params: { email: user.user_email } }" :title="user.user_email">
              {{ user.user_email }}
            </RouterLink>
            <span class="numeric">{{ formatUnixSeconds(user.last_seen_unix, ui.useUtc) }}</span>
          </li>
        </ul>
        <el-empty v-else-if="!loading && !loadError" description="暂无活跃用户" :image-size="48" />
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { apiErrorMessage, translateApiDetail } from "@/api/client";
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { fetchActiveUsers, fetchHealth, fetchSummary, fetchTopDomains } from "@/api/audit";
import { useUiStore } from "@/stores/ui";
import type { ActiveUser, DomainHit, HealthResponse, SummaryStats } from "@/types";
import { formatUnixSeconds } from "@/utils/time";

const ui = useUiStore();
const loading = ref(false);
const windowValue = ref("5m");
const summary = ref<SummaryStats>();
const health = ref<HealthResponse>();
const loadError = ref("");
const domains = ref<DomainHit[]>([]);
const activeUsers = ref<ActiveUser[]>([]);
const rankedDomains = computed(() => [...domains.value].sort((a, b) => b.hits - a.hits));
let timer: number | undefined;
let requestId = 0;

async function reload() {
  const id = ++requestId;
  loading.value = true;
  try {
    const [healthResult, trafficResult] = await Promise.allSettled([
      fetchHealth(),
      Promise.all([fetchSummary(windowValue.value), fetchTopDomains(windowValue.value, 12), fetchActiveUsers(30, 30)]),
    ]);
    if (id !== requestId) return;
    if (healthResult.status === "fulfilled") health.value = healthResult.value;
    if (trafficResult.status === "rejected") {
      loadError.value = apiErrorMessage(trafficResult.reason, "加载概览数据失败");
      summary.value = undefined;
      domains.value = [];
      activeUsers.value = [];
      return;
    }
    const [summaryResult, topResult, usersResult] = trafficResult.value;
    summary.value = summaryResult;
    domains.value = topResult;
    activeUsers.value = usersResult;
    loadError.value = "";
  } finally {
    if (id === requestId) loading.value = false;
  }
}

watch(windowValue, () => {
  reload();
});

onMounted(() => {
  reload();
  timer = window.setInterval(() => { if (!loading.value) void reload(); }, 15000);
});

onUnmounted(() => {
  requestId++;
  if (timer) {
    window.clearInterval(timer);
  }
});
</script>

<style scoped>
.overview-status { margin-bottom: 12px; }

.overview-grid {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  align-items: start;
  gap: 14px;
}

.overview-heading {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 6px;
}

.overview-heading span {
  color: var(--text-sub);
  font-size: 13px;
}

.domain-ranking,
.active-users {
  list-style: none;
  padding: 0;
  margin: 0;
}

.domain-ranking li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(32px, 1fr) auto;
  align-items: center;
  gap: 12px;
  min-height: 34px;
  font-size: 13px;
}

.rank-domain,
.active-users a {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rank-track {
  height: 7px;
  border-radius: 999px;
  background: #eaf0f7;
}

.rank-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--accent-2);
}

.rank-count { text-align: right; }

.active-users li {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  column-gap: 8px;
  padding: 9px 0;
  border-bottom: 1px solid var(--panel-border);
  font-size: 13px;
}

.active-users a { color: #174eae; }
.active-users .numeric { color: var(--text-sub); }

@media (max-width: 930px) {
  .overview-grid { grid-template-columns: minmax(0, 1fr); }
}
</style>
