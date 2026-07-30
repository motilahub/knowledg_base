<script setup lang="ts">
import DatabaseOutlined from '@ant-design/icons-vue/DatabaseOutlined'
import FileTextOutlined from '@ant-design/icons-vue/FileTextOutlined'
import MenuFoldOutlined from '@ant-design/icons-vue/MenuFoldOutlined'
import MenuUnfoldOutlined from '@ant-design/icons-vue/MenuUnfoldOutlined'
import MessageOutlined from '@ant-design/icons-vue/MessageOutlined'
import MonitorOutlined from '@ant-design/icons-vue/MonitorOutlined'
import zhCN from 'ant-design-vue/es/locale/zh_CN'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()
const siderCollapsed = ref(false)
const appTitle = __VITE_APP_TITLE__
const appDescription = __VITE_APP_DESCRIPTION__
const environmentLabel = `${__APP_ENV__} · v${__APP_VERSION__}`
const selectedKeys = computed(() => [String(route.name ?? 'status')])
const pageTitle = computed(() => String(route.meta.title ?? __VITE_APP_TITLE__))
const isWorkspacePage = computed(() => route.meta.workspace === true)

function navigate({ key }: { key: string }) {
  void router.push({ name: key })
}

function handleSiderBreakpoint(broken: boolean) {
  if (broken) siderCollapsed.value = true
}
</script>

<template>
  <a-config-provider :locale="zhCN">
    <a-layout class="admin-layout" :class="{ 'sider-collapsed': siderCollapsed }">
    <a-layout-sider
      class="admin-sider"
      :collapsed="siderCollapsed"
      :collapsed-width="72"
      :trigger="null"
      :width="232"
      breakpoint="lg"
      @breakpoint="handleSiderBreakpoint"
    >
      <div class="brand">
        <div class="brand-mark">知</div>
        <div v-if="!siderCollapsed" class="brand-copy">
          <div class="brand-title">{{ appTitle }}</div>
          <div class="brand-subtitle">{{ appDescription }}</div>
        </div>
      </div>
      <a-menu
        :selected-keys="selectedKeys"
        mode="inline"
        theme="dark"
        class="admin-menu"
        @click="navigate"
      >
        <a-menu-item key="chat">
          <template #icon><MessageOutlined /></template>
          开始问询
        </a-menu-item>
        <a-menu-item key="documents">
          <template #icon><FileTextOutlined /></template>
          文档管理
        </a-menu-item>
        <a-menu-item key="knowledge-bases">
          <template #icon><DatabaseOutlined /></template>
          知识库管理
        </a-menu-item>
        <a-menu-item key="status">
          <template #icon><MonitorOutlined /></template>
          系统状态
        </a-menu-item>
      </a-menu>
    </a-layout-sider>

    <a-layout class="admin-main">
      <a-layout-header class="admin-header">
        <div class="header-leading">
          <a-button
            type="text"
            class="sider-toggle"
            :aria-label="siderCollapsed ? '展开菜单' : '收起菜单'"
            @click="siderCollapsed = !siderCollapsed"
          >
            <MenuUnfoldOutlined v-if="siderCollapsed" />
            <MenuFoldOutlined v-else />
          </a-button>
          <div class="header-title">{{ pageTitle }}</div>
        </div>
        <div class="header-env">
          <span class="env-dot" />
          <span>{{ environmentLabel }}</span>
        </div>
      </a-layout-header>

      <a-layout-content
        class="admin-content"
        :class="{ 'admin-content-workspace': isWorkspacePage }"
      >
        <div class="admin-page-body"><router-view /></div>
        <footer class="admin-footer">{{ appDescription }}</footer>
      </a-layout-content>
    </a-layout>
    </a-layout>
  </a-config-provider>
</template>
