<template>
  <el-table :data="rows" v-loading="loading" size="small" max-height="var(--audit-table-max-height)" class="audit-table">
    <el-table-column type="expand" width="36">
      <template #default="{ row }">
        <dl class="row-details">
          <div><dt>来源地址</dt><dd>{{ row.src || "—" }}</dd></div>
          <div><dt>来源位置</dt><dd>{{ geoForRow(row) }}</dd></div>
          <div><dt>端口 / 协议</dt><dd>{{ row.dest_port ?? "—" }} / {{ row.protocol || "—" }}</dd></div>
          <div><dt>路由</dt><dd>{{ row.detour || "—" }}</dd></div>
          <div v-if="row.reason"><dt>原因</dt><dd>{{ row.reason }}</dd></div>
          <div v-if="row.node_id"><dt>节点</dt><dd>{{ row.node_id }}</dd></div>
        </dl>
      </template>
    </el-table-column>
    <el-table-column label="时间" width="158" class-name="numeric">
      <template #default="{ row }">{{ formatDateTime(row.event_time, useUtc) }}</template>
    </el-table-column>
    <el-table-column v-if="showUser" prop="user_email" label="用户" min-width="95" show-overflow-tooltip />
    <el-table-column prop="dest_host" label="目标" min-width="160" show-overflow-tooltip />
    <el-table-column prop="src" label="来源" min-width="142" show-overflow-tooltip>
      <template #default="{ row }">{{ parseSourceIp(row.src) || row.src || "—" }}</template>
    </el-table-column>
    <el-table-column label="状态" width="96">
      <template #default="{ row }">
        <el-tag :type="row.status === 'accepted' ? 'success' : row.status === 'rejected' ? 'danger' : 'info'" size="small" effect="plain">
          {{ eventLabel(row.status) }}
        </el-tag>
      </template>
    </el-table-column>
  </el-table>
</template>

<script setup lang="ts">
import { eventLabel } from "@/utils/labels";
import type { AccessEventRow } from "@/types";
import { parseSourceIp } from "@/utils/net";
import { formatDateTime } from "@/utils/time";

defineProps<{
  rows: AccessEventRow[];
  loading: boolean;
  useUtc: boolean;
  showUser?: boolean;
  geoForRow: (row: AccessEventRow) => string;
}>();
</script>
