<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()
const selectedKeys = computed(() => [String(route.name ?? 'status')])

function navigate({ key }: { key: string }) {
  void router.push({ name: key })
}
</script>

<template>
  <a-layout class="app-shell">
    <a-layout-header class="app-header">
      <div class="brand">知识库</div>
      <a-menu
        :selected-keys="selectedKeys"
        mode="horizontal"
        theme="dark"
        class="app-menu"
        @click="navigate"
      >
        <a-menu-item key="status">系统状态</a-menu-item>
        <a-menu-item key="documents">文档</a-menu-item>
        <a-menu-item key="knowledge-bases">知识库</a-menu-item>
      </a-menu>
    </a-layout-header>
    <a-layout-content class="app-content">
      <router-view />
    </a-layout-content>
  </a-layout>
</template>
