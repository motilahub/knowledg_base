<script setup lang="ts">
import PlusOutlined from '@ant-design/icons-vue/PlusOutlined'
import ReloadOutlined from '@ant-design/icons-vue/ReloadOutlined'
import axios from 'axios'
import { message } from 'ant-design-vue'
import { onMounted, reactive, ref } from 'vue'

import { api } from '../services/api'
import type { KnowledgeBaseRecord } from '../types/knowledge-base'

const knowledgeBases = ref<KnowledgeBaseRecord[]>([])
const loading = ref(false)
const creating = ref(false)
const createOpen = ref(false)
const form = reactive({ name: '', description: '' })
const columns = [
  { title: '名称', dataIndex: 'name', key: 'name' },
  { title: '说明', dataIndex: 'description', key: 'description' },
  { title: '文档数', dataIndex: 'document_count', key: 'document_count', width: 100 },
  { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 190 },
]

function errorMessage(error: unknown) {
  if (axios.isAxiosError(error)) return error.response?.data?.detail ?? error.message
  return error instanceof Error ? error.message : '请求失败'
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: __APP_TIMEZONE__,
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  }).format(new Date(value))
}

async function loadKnowledgeBases() {
  loading.value = true
  try {
    const { data } = await api.get<KnowledgeBaseRecord[]>('/knowledge-bases')
    knowledgeBases.value = data
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    loading.value = false
  }
}

async function createKnowledgeBase() {
  const name = form.name.trim()
  if (!name) {
    void message.warning('请输入知识库名称')
    return
  }
  creating.value = true
  try {
    await api.post('/knowledge-bases', {
      name,
      description: form.description.trim() || null,
    })
    createOpen.value = false
    form.name = ''
    form.description = ''
    void message.success('知识库创建成功')
    await loadKnowledgeBases()
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    creating.value = false
  }
}

onMounted(loadKnowledgeBases)
</script>

<template>
  <section class="page-section">
    <div class="page-heading">
      <div>
        <h1>知识库</h1>
        <p>知识库及其文档集合</p>
      </div>
      <div class="heading-actions">
        <a-tooltip title="刷新列表">
          <a-button :loading="loading" aria-label="刷新知识库列表" @click="loadKnowledgeBases">
            <template #icon><ReloadOutlined /></template>
          </a-button>
        </a-tooltip>
        <a-button type="primary" @click="createOpen = true">
          <template #icon><PlusOutlined /></template>
          新建知识库
        </a-button>
      </div>
    </div>

    <div class="document-list">
      <a-table
        row-key="id"
        :columns="columns"
        :data-source="knowledgeBases"
        :loading="loading"
        :pagination="false"
        :scroll="{ x: 720 }"
      >
        <template #bodyCell="{ column, record }">
          <template v-if="column.key === 'description'">{{ record.description || '-' }}</template>
          <template v-else-if="column.key === 'created_at'">{{ formatDate(record.created_at) }}</template>
        </template>
        <template #emptyText><a-empty description="暂无知识库" /></template>
      </a-table>
    </div>

    <a-modal
      v-model:open="createOpen"
      title="新建知识库"
      :confirm-loading="creating"
      ok-text="创建"
      cancel-text="取消"
      @ok="createKnowledgeBase"
    >
      <a-form layout="vertical">
        <a-form-item label="名称" required>
          <a-input v-model:value="form.name" :maxlength="255" placeholder="请输入知识库名称" />
        </a-form-item>
        <a-form-item label="说明">
          <a-textarea v-model:value="form.description" :maxlength="1000" :rows="4" />
        </a-form-item>
      </a-form>
    </a-modal>
  </section>
</template>
