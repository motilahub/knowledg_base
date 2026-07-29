<script setup lang="ts">
import InboxOutlined from '@ant-design/icons-vue/InboxOutlined'
import ReloadOutlined from '@ant-design/icons-vue/ReloadOutlined'
import axios from 'axios'
import { message, Table as ATable, Upload } from 'ant-design-vue'
import type { UploadProps } from 'ant-design-vue'
import { onMounted, ref } from 'vue'

import { api } from '../services/api'
import type { DocumentRecord } from '../types/document'

const documents = ref<DocumentRecord[]>([])
const loading = ref(false)
const uploading = ref(false)
const AUploadDragger = Upload.Dragger
const uploadAccept = __ALLOWED_DOCUMENT_EXTENSIONS__
const uploadHint = `单个文件不超过 ${__MAX_UPLOAD_SIZE_MB__} MB`

const columns = [
  { title: '文件名', dataIndex: 'original_name', key: 'original_name' },
  { title: '大小', dataIndex: 'file_size', key: 'file_size', width: 120 },
  { title: '状态', dataIndex: 'status', key: 'status', width: 100 },
  { title: '上传时间', dataIndex: 'created_at', key: 'created_at', width: 190 },
]

function errorMessage(error: unknown) {
  if (axios.isAxiosError(error)) {
    return error.response?.data?.detail ?? error.message
  }
  return error instanceof Error ? error.message : '请求失败'
}

function formatFileSize(size: number) {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: __APP_TIMEZONE__,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

async function loadDocuments() {
  loading.value = true
  try {
    const { data } = await api.get<DocumentRecord[]>('/documents')
    documents.value = data
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    loading.value = false
  }
}

const uploadDocument: UploadProps['customRequest'] = async (options) => {
  if (typeof options.file === 'string') {
    options.onError?.(new Error('无效的上传文件。'))
    return
  }

  const formData = new FormData()
  formData.append('file', options.file)
  uploading.value = true
  try {
    const { data } = await api.post<DocumentRecord>('/documents/upload', formData, {
      onUploadProgress(progressEvent) {
        if (progressEvent.total) {
          options.onProgress?.({ percent: progressEvent.loaded / progressEvent.total * 100 })
        }
      },
    })
    options.onSuccess?.(data)
    void message.success(`${data.original_name} 上传成功`)
    await loadDocuments()
  } catch (error) {
    const uploadError = new Error(errorMessage(error))
    options.onError?.(uploadError)
    void message.error(uploadError.message)
  } finally {
    uploading.value = false
  }
}

onMounted(loadDocuments)
</script>

<template>
  <section class="page-section">
    <div class="page-heading">
      <div>
        <h1>文档</h1>
        <p>已上传的原始文件</p>
      </div>
      <a-tooltip title="刷新列表">
        <a-button :loading="loading" aria-label="刷新文档列表" @click="loadDocuments">
          <template #icon><ReloadOutlined /></template>
        </a-button>
      </a-tooltip>
    </div>

    <a-upload-dragger
      name="file"
      :accept="uploadAccept"
      :custom-request="uploadDocument"
      :disabled="uploading"
      :show-upload-list="false"
      class="document-uploader"
    >
      <p class="ant-upload-drag-icon"><InboxOutlined /></p>
      <p class="ant-upload-text">上传文档</p>
      <p class="ant-upload-hint">{{ uploadHint }}</p>
    </a-upload-dragger>

    <div class="document-list">
      <a-table
        row-key="id"
        :columns="columns"
        :data-source="documents"
        :loading="loading"
        :pagination="false"
        :scroll="{ x: 720 }"
      >
        <template #bodyCell="{ column, record }">
          <template v-if="column.key === 'file_size'">
            {{ formatFileSize(record.file_size) }}
          </template>
          <template v-else-if="column.key === 'status'">
            <a-tag color="success">已上传</a-tag>
          </template>
          <template v-else-if="column.key === 'created_at'">
            {{ formatDate(record.created_at) }}
          </template>
        </template>
        <template #emptyText>
          <a-empty description="暂无文档" />
        </template>
      </a-table>
    </div>
  </section>
</template>
