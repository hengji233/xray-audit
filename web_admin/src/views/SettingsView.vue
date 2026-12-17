<template>
  <div>
    <h1 class="page-title">设置</h1>
    <el-alert
      v-if="forcePasswordChange"
      title="请先修改管理员密码，再使用其他页面。"
      type="warning"
      show-icon
      :closable="false"
      class="section-gap"
    />
    <el-tabs v-if="!forcePasswordChange" v-model="settingsTab">
      <el-tab-pane name="runtime" label="运行配置" />
      <el-tab-pane name="database" label="MySQL" />
      <el-tab-pane v-if="auth.authEnabled" name="account" label="账户" />
      <el-tab-pane name="history" label="变更历史" />
    </el-tabs>
    <el-card v-if="!forcePasswordChange" v-show="settingsTab === 'runtime'" class="page-card">
      <div class="toolbar">
        <el-button type="primary" :loading="loadingSave" :disabled="forcePasswordChange" @click="save">保存</el-button>
        <el-button :loading="loadingBase" @click="reload">重新加载</el-button>
      </div>

      <el-collapse v-model="activeGroups">
        <el-collapse-item v-for="group in groupedItems" :key="group.group" :name="group.group">
          <template #title>
            <strong>{{ group.label }}</strong>
          </template>
          <div class="group-grid">
            <div v-for="item in group.items" :key="item.config_key" class="setting-item">
              <div class="setting-key">{{ runtimeLabels[item.config_key]?.label ?? item.label }}</div>
              <div class="setting-desc">{{ runtimeLabels[item.config_key]?.description ?? item.description }}</div>
              <div class="setting-row">
                <component
                  :is="inputComponent(item)"
                  v-model="values[item.config_key]"
                  v-bind="inputProps(item)"
                  style="width: 100%"
                >
                  <el-option
                    v-for="option in item.options || []"
                    :key="option"
                    :label="eventLabel(option)"
                    :value="option"
                  />
                </component>
              </div>
              <div class="setting-meta">
                <el-tag size="small" effect="plain">{{ currentSource(item.config_key) }}</el-tag>
                <span>配置键 {{ item.config_key }}</span>
              </div>
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </el-card>

    <el-card v-if="!forcePasswordChange" v-show="settingsTab === 'database'" v-loading="storageLoading" class="page-card">
      <template #header>
        <div class="section-header">
          <strong>MySQL 连接</strong>
          <el-button size="small" :loading="storageStatusLoading" @click="loadStorageStatus">刷新状态</el-button>
        </div>
      </template>

      <el-alert
        v-if="currentStorage?.database_error"
        :title="translateApiDetail(currentStorage.database_error)"
        type="error"
        :closable="false"
        show-icon
      />
      <div class="storage-summary">
        <div>
          <span class="summary-label">已配置</span>
          <el-tag effect="plain">{{ currentStorage?.configured_backend || "MySQL" }}</el-tag>
        </div>
        <div>
          <span class="summary-label">当前生效</span>
          <el-tag :type="currentStorage?.active_backend ? 'success' : 'info'" effect="plain">
            {{ currentStorage?.active_backend || "不可用" }}
          </el-tag>
        </div>
        <div>
          <span class="summary-label">待应用</span>
          <el-tag :type="storageConfig?.pending_backend ? 'warning' : 'info'" effect="plain">
            {{ storageConfig?.pending_backend || "无" }}
          </el-tag>
        </div>
        <div>
          <span class="summary-label">状态</span>
          <span>{{ storageStatusText }}</span>
        </div>
      </div>

      <el-divider />

      <el-form label-position="top" class="storage-form">
        <div class="storage-fields">
          <el-form-item label="主机">
            <el-input v-model="storageForm.mysql_host" placeholder="127.0.0.1" />
          </el-form-item>
          <el-form-item label="端口">
            <el-input-number v-model="storageForm.mysql_port" :min="1" :max="65535" controls-position="right" />
          </el-form-item>
          <el-form-item label="用户">
            <el-input v-model="storageForm.mysql_user" />
          </el-form-item>
          <el-form-item label="数据库">
            <el-input v-model="storageForm.mysql_db" />
          </el-form-item>
          <el-form-item label="字符集">
            <el-input v-model="storageForm.mysql_charset" placeholder="utf8mb4" />
          </el-form-item>
          <el-form-item>
            <template #label>
              密码
              <el-tag v-if="storageForm.mysql_password_configured" type="success" size="small" effect="plain">已配置</el-tag>
            </template>
            <el-input
              v-model="storageSecrets.mysql_password"
              type="password"
              show-password
              autocomplete="new-password"
              placeholder="留空则保留当前密码"
            />
          </el-form-item>
        </div>

      </el-form>

      <div class="storage-actions">
        <el-button :loading="storageTesting" @click="testStorage">测试连接</el-button>
        <el-button type="primary" :loading="storageSaving" @click="saveStorage">保存配置</el-button>
        <el-button
          type="warning"
          plain
          :loading="storageActivating"
          :disabled="!storageConfig?.pending_backend"
          @click="confirmActivateStorage"
        >
          应用已保存配置
        </el-button>
      </div>

      <el-divider content-position="left">运行状态</el-divider>
      <el-descriptions :column="2" border size="small" class="status-details">
        <el-descriptions-item v-for="entry in storageStatusEntries" :key="entry.key" :label="entry.label">
          {{ entry.value }}
        </el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-card v-if="auth.authEnabled" v-show="forcePasswordChange || settingsTab === 'account'" class="page-card">
      <template #header>修改密码</template>
      <div class="toolbar">
        <el-input
          v-model="passwordForm.oldPassword"
          type="password"
          show-password
          placeholder="当前密码"
          style="width: 220px"
        />
        <el-input
          v-model="passwordForm.newPassword"
          type="password"
          show-password
          placeholder="新密码"
          style="width: 240px"
        />
        <el-button type="primary" :loading="passwordSaving" @click="submitChangePassword">更新密码</el-button>
      </div>
    </el-card>

    <el-card v-if="!forcePasswordChange" v-show="settingsTab === 'history'" class="page-card">
      <template #header>配置变更历史</template>
      <el-table :data="historyRows" border size="small" height="340">
        <el-table-column prop="changed_at" label="时间" min-width="180" />
        <el-table-column prop="changed_by" label="操作人" width="120" />
        <el-table-column prop="source_ip" label="来源 IP" width="140" />
        <el-table-column prop="config_key" label="配置键" min-width="220" />
        <el-table-column prop="old_value_json" label="旧值" min-width="220" show-overflow-tooltip />
        <el-table-column prop="new_value_json" label="新值" min-width="220" show-overflow-tooltip />
      </el-table>
      <ResultPagination :total="historyTotal" :page="historyPage" :page-size="historyPageSize" :sizes="[20, 50, 100]"
        @page="onHistoryPageChange" @size="onHistoryPageSizeChange" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { apiErrorMessage, translateApiDetail } from "@/api/client";
import { eventLabel } from "@/utils/labels";
import { runtimeGroups, runtimeLabels } from "@/utils/runtimeLabels";
import ResultPagination from "@/components/ResultPagination.vue";
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  activateStorage,
  changePassword,
  getConfigCurrent,
  getConfigHistory,
  getConfigSchema,
  getStorageConfig,
  getStorageStatus,
  testStorageConnection,
  updateConfigCurrent,
  updateStorageConfig,
} from "@/api/audit";
import type {
  RuntimeConfigCurrentItem,
  RuntimeConfigHistoryItem,
  RuntimeConfigSchemaItem,
  StorageBackend,
  StorageConfigPayload,
  StorageConfigResponse,
  StorageConnectionConfig,
  StorageStatusResponse,
} from "@/types";
import { useAuthStore } from "@/stores/auth";

interface GroupBlock {
  group: string;
  label: string;
  items: RuntimeConfigSchemaItem[];
}

const schemaItems = ref<RuntimeConfigSchemaItem[]>([]);
const currentItems = ref<RuntimeConfigCurrentItem[]>([]);
const values = reactive<Record<string, unknown>>({});
const loadingBase = ref(false);
const loadingSave = ref(false);
const passwordSaving = ref(false);
const settingsTab = ref("runtime");
const activeGroups = ref<string[]>([]);
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const passwordForm = reactive({
  oldPassword: "",
  newPassword: "",
});
const forcePasswordChange = computed(
  () => auth.authEnabled && (auth.mustChangePassword || String(route.query.force_password_change || "") === "1")
);

const historyRows = ref<RuntimeConfigHistoryItem[]>([]);
const historyTotal = ref(0);
const historyPage = ref(1);
const historyPageSize = ref(50);
const storageConfig = ref<StorageConfigResponse | null>(null);
const storageStatus = ref<StorageStatusResponse>({});
const storageBackend: StorageBackend = "mysql";
const currentStorage = computed(() => storageStatus.value.database_available === undefined ? storageConfig.value : storageStatus.value);
const storageLoading = ref(false);
const storageStatusLoading = ref(false);
const storageSaving = ref(false);
const storageTesting = ref(false);
const storageActivating = ref(false);
const storageForm = reactive<StorageConnectionConfig>({
  mysql_host: "",
  mysql_port: 3306,
  mysql_user: "",
  mysql_db: "",
  mysql_charset: "utf8mb4",
  mysql_password_configured: false,
});
const storageSecrets = reactive({ mysql_password: "" });

const storageStatusText = computed(() => formatStatusValue(storageStatus.value.status ?? storageConfig.value?.status));
const storageStatusEntries = computed(() => {
  const details: Record<string, unknown> = { ...storageStatus.value };
  delete details.active_backend;
  delete details.pending_backend;
  delete details.status;
  delete details.config;
  delete details.database_error;
  delete details.configured_backend;
  const entries = Object.entries(details).map(([key, value]) => ({
    key,
    label: key === "database_available" ? "数据库可连接" : key,
    value: formatStatusValue(value),
  }));
  return entries.length ? entries : [{ key: "status", label: "状态", value: storageStatusText.value }];
});

const groupedItems = computed<GroupBlock[]>(() => {
  const grouped: Record<string, GroupBlock> = {};
  for (const item of schemaItems.value) {
    if (!grouped[item.group]) {
      grouped[item.group] = {
        group: item.group,
        label: runtimeGroups[item.group] || item.group_label || item.group,
        items: [],
      };
    }
    grouped[item.group].items.push(item);
  }
  return Object.values(grouped);
});

function inputComponent(item: RuntimeConfigSchemaItem): string {
  if (item.value_type === "bool") {
    return "el-switch";
  }
  if (item.value_type === "enum") {
    return "el-select";
  }
  if (item.value_type === "int" || item.value_type === "float") {
    return "el-input-number";
  }
  return "el-input";
}

function inputProps(item: RuntimeConfigSchemaItem): Record<string, unknown> {
  if (item.value_type === "bool") {
    return { "inline-prompt": true, "active-text": "开启", "inactive-text": "关闭" };
  }
  if (item.value_type === "enum") {
    return { clearable: false };
  }
  if (item.value_type === "int") {
    return {
      controls: true,
      precision: 0,
      min: item.min_value ?? undefined,
      max: item.max_value ?? undefined,
    };
  }
  if (item.value_type === "float") {
    return {
      controls: true,
      precision: 3,
      min: item.min_value ?? undefined,
      max: item.max_value ?? undefined,
    };
  }
  return { clearable: true };
}

function currentSource(configKey: string): string {
  const row = currentItems.value.find((x) => x.config_key === configKey);
  if (!row) {
    return "未知";
  }
  return row.source === "db" ? "数据库覆盖" : "环境变量默认值";
}

function formatStatusValue(value: unknown): string {
  if (value === null || value === undefined || value === "") {
    return "未知";
  }
  if (typeof value === "boolean") return value ? "是" : "否";
  if (value === "active") return "已生效";
  if (value === "pending") return "待应用";
  if (value === "unavailable") return "不可用";
  if (typeof value === "object") {
    return JSON.stringify(value);
  }
  return String(value);
}

function applyStorageConfig(data: StorageConfigResponse) {
  storageConfig.value = data;
  Object.assign(storageForm, data.config);
  storageSecrets.mysql_password = "";
}

function storagePayload(): StorageConfigPayload {
  const config: Partial<StorageConnectionConfig> = {
    mysql_host: storageForm.mysql_host,
    mysql_port: storageForm.mysql_port,
    mysql_user: storageForm.mysql_user,
    mysql_db: storageForm.mysql_db,
    mysql_charset: storageForm.mysql_charset,
  };
  if (storageSecrets.mysql_password) config.mysql_password = storageSecrets.mysql_password;
  return { backend: storageBackend, config };
}

async function loadStorage() {
  storageLoading.value = true;
  try {
    const config = await getStorageConfig();
    applyStorageConfig(config);
    storageStatus.value = { ...config };
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, "加载存储设置失败"));
  } finally {
    storageLoading.value = false;
  }
}

async function loadStorageStatus() {
  storageStatusLoading.value = true;
  try {
    storageStatus.value = await getStorageStatus();
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, "加载存储状态失败"));
  } finally {
    storageStatusLoading.value = false;
  }
}

async function saveStorage() {
  storageSaving.value = true;
  try {
    applyStorageConfig(await updateStorageConfig(storagePayload()));
    await loadStorageStatus();
    ElMessage.success("已保存存储配置");
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, "保存存储配置失败"));
  } finally {
    storageSaving.value = false;
  }
}

async function testStorage() {
  storageTesting.value = true;
  try {
    await testStorageConnection(storagePayload());
    ElMessage.success("MySQL 连接成功");
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, "MySQL 连接失败"));
  } finally {
    storageTesting.value = false;
  }
}

async function confirmActivateStorage() {
  try {
    await ElMessageBox.confirm(
      "确定应用已保存的 MySQL 连接配置吗？",
      "确认应用 MySQL 配置",
      { type: "warning", confirmButtonText: "应用", cancelButtonText: "取消" }
    );
  } catch {
    return;
  }
  storageActivating.value = true;
  try {
    await activateStorage(storageBackend);
    await loadStorage();
    ElMessage.success("MySQL 配置已生效");
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, "应用存储配置失败"));
  } finally {
    storageActivating.value = false;
  }
}

async function reload() {
  loadingBase.value = true;
  try {
    const [schema, current] = await Promise.all([getConfigSchema(), getConfigCurrent()]);
    schemaItems.value = schema;
    currentItems.value = current;
    for (const row of current) {
      values[row.config_key] = row.value;
    }
    await loadHistory();
  } catch {
    ElMessage.error("加载设置失败");
  } finally {
    loadingBase.value = false;
  }
}

async function save() {
  loadingSave.value = true;
  try {
    const payload: Record<string, unknown> = {};
    for (const item of schemaItems.value) {
      payload[item.config_key] = values[item.config_key];
    }
    const updated = await updateConfigCurrent(payload);
    currentItems.value = updated;
    ElMessage.success("已保存并即时生效");
    await loadHistory();
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, "保存失败"));
  } finally {
    loadingSave.value = false;
  }
}

async function submitChangePassword() {
  if (!passwordForm.oldPassword || !passwordForm.newPassword) {
    ElMessage.error("请输入当前密码和新密码");
    return;
  }
  passwordSaving.value = true;
  try {
    await changePassword(passwordForm.oldPassword, passwordForm.newPassword);
    await auth.refresh();
    if (!auth.mustChangePassword && String(route.query.force_password_change || "") === "1") {
      await router.replace({ path: "/settings" });
      await reload();
    }
    passwordForm.oldPassword = "";
    passwordForm.newPassword = "";
    ElMessage.success("密码已更新");
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, "修改密码失败"));
  } finally {
    passwordSaving.value = false;
  }
}

async function loadHistory() {
  const data = await getConfigHistory(historyPage.value, historyPageSize.value);
  historyRows.value = data.items;
  historyTotal.value = data.total;
}

async function onHistoryPageChange(nextPage: number) {
  historyPage.value = nextPage;
  await loadHistory();
}

async function onHistoryPageSizeChange(nextSize: number) {
  historyPageSize.value = nextSize;
  historyPage.value = 1;
  await loadHistory();
}

onMounted(() => {
  if (!forcePasswordChange.value) {
    reload();
    loadStorage();
  }
});
</script>

<style scoped>
.group-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 12px;
}

.setting-item {
  min-width: 0;
  padding: 14px;
  border: 1px solid var(--panel-border);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.55);
}

.setting-key {
  font-size: 15px;
  font-weight: 700;
}

.setting-desc {
  font-size: 12px;
  color: #587182;
  margin-top: 4px;
  min-height: 32px;
}

.setting-row {
  margin-top: 10px;
}

.setting-meta {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: #587182;
}

.section-header,
.storage-summary,
.storage-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.section-header {
  justify-content: space-between;
}

.storage-summary {
  gap: 24px;
}

.storage-summary > div {
  display: flex;
  align-items: center;
  gap: 8px;
}

.summary-label {
  color: var(--text-sub);
  font-size: 13px;
}

.storage-form {
  max-width: 980px;
}

.storage-fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  column-gap: 18px;
}

.storage-fields .wide-field {
  grid-column: 1 / -1;
}

.storage-fields :deep(.el-input-number) {
  width: 100%;
}

.storage-fields :deep(.el-form-item__label) {
  display: flex;
  align-items: center;
  gap: 8px;
}

.storage-actions {
  margin-top: 6px;
}

.status-details {
  width: 100%;
}

.status-details :deep(.el-descriptions__content) {
  overflow-wrap: anywhere;
}

@media (max-width: 700px) {
  .group-grid,
  .storage-fields {
    grid-template-columns: 1fr;
  }

  .storage-fields .wide-field {
    grid-column: auto;
  }

  .status-details :deep(.el-descriptions__body) {
    overflow-x: auto;
  }
}
</style>
