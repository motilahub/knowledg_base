<script setup lang="ts">
import DatabaseOutlined from '@ant-design/icons-vue/DatabaseOutlined'
import FileTextOutlined from '@ant-design/icons-vue/FileTextOutlined'
import MenuOutlined from '@ant-design/icons-vue/MenuOutlined'
import MessageOutlined from '@ant-design/icons-vue/MessageOutlined'
import MonitorOutlined from '@ant-design/icons-vue/MonitorOutlined'
import zhCN from 'ant-design-vue/es/locale/zh_CN'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()
const navigationOpen = ref(false)
const productName = __VITE_APP_TITLE__
const appDescription = __VITE_APP_DESCRIPTION__
const environmentLabel = `${__APP_ENV__} · v${__APP_VERSION__}`
const selectedKeys = computed(() => [String(route.name ?? 'status')])
const pageTitle = computed(() => String(route.meta.title ?? __VITE_APP_TITLE__))
const isWorkspacePage = computed(() => route.meta.workspace === true)

function navigate({ key }: { key: string }) {
  navigationOpen.value = false
  if (route.name !== key) void router.push({ name: key })
}

function openNewChat() {
  void router.push({
    name: 'chat',
    query: { new: crypto.randomUUID() },
  })
}
</script>

<template>
  <a-config-provider :locale="zhCN">
    <a-layout class="admin-layout">
      <a-layout class="admin-main">
        <a-layout-header class="admin-header">
          <button
            type="button"
            class="header-leading header-product-home"
            aria-label="返回政策问询新会话"
            @click="openNewChat"
          >
            <span class="header-product-logo" aria-hidden="true">
              <DatabaseOutlined />
            </span>
            <strong class="header-product-name">{{ productName }}</strong>
          </button>
          <div class="header-title">{{ pageTitle }}</div>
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

    <div
      class="floating-navigation"
      :class="{ 'floating-navigation-chat': route.name === 'chat' }"
    >
      <a-dropdown
        v-model:open="navigationOpen"
        placement="topLeft"
        :trigger="['click']"
        overlay-class-name="floating-nav-overlay"
      >
        <a-button
          type="primary"
          shape="circle"
          class="floating-nav-trigger"
          aria-label="打开系统菜单"
        >
          <template #icon><MenuOutlined /></template>
        </a-button>
        <template #overlay>
          <a-menu
            :selected-keys="selectedKeys"
            class="floating-nav-menu"
            @click="navigate"
          >
            <a-menu-item key="chat">
              <template #icon><MessageOutlined /></template>
              政策问询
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
        </template>
      </a-dropdown>
    </div>
  </a-config-provider>
</template>
