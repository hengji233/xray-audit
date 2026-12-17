<template>
  <router-view v-if="isLoginPage" />
  <el-container v-else class="app-shell">
    <el-header class="app-header">
      <div class="app-brand">
        <div class="title">Xray Audit</div>
      </div>
      <div class="app-actions">
        <el-tag size="small" effect="dark">{{ auth.username || "访客" }}</el-tag>
        <el-switch
          v-model="ui.useUtc"
          active-text="UTC"
          inactive-text="本地"
          inline-prompt
          @change="ui.persist()"
        />
        <el-button v-if="auth.authEnabled" size="small" @click="logout">退出登录</el-button>
      </div>
    </el-header>
    <el-container class="app-body">
      <el-aside width="164px" class="app-aside">
        <el-menu :default-active="activePath" router>
          <el-menu-item index="/">概览</el-menu-item>
          <el-menu-item index="/events">访问事件</el-menu-item>
          <el-menu-item index="/errors">错误日志</el-menu-item>
          <el-menu-item index="/users">用户</el-menu-item>
          <el-menu-item index="/settings">设置</el-menu-item>
          <el-menu-item index="/system">系统</el-menu-item>
        </el-menu>
      </el-aside>
      <el-main class="app-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useUiStore } from "@/stores/ui";
import { useAuthStore } from "@/stores/auth";

const route = useRoute();
const router = useRouter();
const ui = useUiStore();
const auth = useAuthStore();
ui.restore();

const isLoginPage = computed(() => route.path === "/login");

const activePath = computed(() => {
  if (route.path.startsWith("/users/")) {
    return "/users";
  }
  return route.path || "/";
});

async function logout() {
  await auth.logout();
  await router.replace("/login");
}
</script>

<style scoped>
.app-shell {
  min-height: 100%;
}

.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  height: 56px;
  padding: 0 clamp(12px, 2vw, 24px);
  background: #15283b;
  color: #fff;
}

.app-brand .title {
  font-size: 19px;
  font-weight: 700;
}

.app-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.app-body,
.app-main {
  min-width: 0;
}

.app-aside {
  border-right: 1px solid var(--panel-border);
  background: #fff;
}

.app-aside :deep(.el-menu) {
  border: 0;
  padding: 12px 8px;
}

.app-aside :deep(.el-menu-item) {
  height: 42px;
  padding: 0 12px;
  border-radius: 6px;
}

.app-aside :deep(.is-active) {
  background: #eaf2ff;
  color: #174eae;
  font-weight: 600;
}

.app-main {
  padding: clamp(12px, 2vw, 24px);
}

@media (max-width: 760px) {
  .app-body {
    flex-direction: column;
  }

  .app-aside {
    width: 100%;
    border-right: 0;
    border-bottom: 1px solid var(--panel-border);
  }

  .app-aside :deep(.el-menu) {
    display: flex;
    flex-wrap: wrap;
    padding: 4px 8px;
  }

  .app-aside :deep(.el-menu-item) {
    height: 36px;
    padding: 0 9px;
  }
}
</style>
