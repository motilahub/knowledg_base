<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../services/api'
import type { ComponentStatus, HealthResponse } from '../types/health'

const loading = ref(false)
const error = ref('')
const health = ref<HealthResponse | null>(null)

const labels: Record<string, string> = {
  api: 'FastAPI',
  postgresql: 'PostgreSQL',
  chroma: 'Chroma',
  llm: 'LLM',
  paddleocr: 'PaddleOCR',
}

const components = computed(() =>
  Object.entries(health.value?.components ?? {}).map(([key, value]) => ({
    key,
    label: labels[key] ?? key,
    value,
  })),
)

function statusColor(status: string) {
  if (['ok', 'available', 'configured'].includes(status)) return 'success'
  if (status === 'unconfigured') return 'warning'
  return 'error'
}

function statusText(status: string) {
  const texts: Record<string, string> = {
    ok: '正常',
    available: '可用',
    configured: '已配置',
    unconfigured: '未配置',
    unavailable: '不可用',
    error: '异常',
  }
  return texts[status] ?? status
}

function details(component: ComponentStatus) {
  return [component.provider, component.model, component.language, component.collection]
    .filter(Boolean)
    .join(' / ')
}

async function loadHealth() {
  loading.value = true
  error.value = ''
  try {
    const { data } = await api.get<HealthResponse>('/health')
    health.value = data
  } catch (requestError) {
    error.value = requestError instanceof Error ? requestError.message : '服务请求失败'
  } finally {
    loading.value = false
  }
}

onMounted(loadHealth)
</script>

<template>
  <section class="page-section">
    <div class="page-heading">
      <div>
        <h1>系统状态</h1>
        <p>基础服务连接与运行状态</p>
      </div>
      <a-button :loading="loading" @click="loadHealth">刷新</a-button>
    </div>

    <a-alert v-if="error" :message="error" type="error" show-icon />
    <a-spin :spinning="loading">
      <div class="status-grid">
        <a-card v-for="component in components" :key="component.key" size="small">
          <div class="status-row">
            <strong>{{ component.label }}</strong>
            <a-tag :color="statusColor(component.value.status)">
              {{ statusText(component.value.status) }}
            </a-tag>
          </div>
          <p v-if="details(component.value)" class="component-detail">
            {{ details(component.value) }}
          </p>
          <p v-if="component.value.detail" class="component-error">
            {{ component.value.detail }}
          </p>
        </a-card>
      </div>
    </a-spin>
  </section>
</template>

