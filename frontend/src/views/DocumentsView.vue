<script setup lang="ts">
import EyeOutlined from '@ant-design/icons-vue/EyeOutlined'
import DeleteOutlined from '@ant-design/icons-vue/DeleteOutlined'
import DownOutlined from '@ant-design/icons-vue/DownOutlined'
import PlayCircleOutlined from '@ant-design/icons-vue/PlayCircleOutlined'
import UploadOutlined from '@ant-design/icons-vue/UploadOutlined'
import axios from 'axios'
import { message, Modal } from 'ant-design-vue'
import type { MenuProps, TablePaginationConfig, TableProps, UploadProps } from 'ant-design-vue'
import { computed, onMounted, reactive, ref } from 'vue'

import { api } from '../services/api'
import type {
  DocumentChunkRecord,
  DocumentListResponse,
  DocumentRecord,
} from '../types/document'
import type { KnowledgeBaseRecord } from '../types/knowledge-base'

const documents = ref<DocumentRecord[]>([])
const knowledgeBases = ref<KnowledgeBaseRecord[]>([])
const selectedKnowledgeBaseId = ref<string>()
const keyword = ref('')
const statusFilter = ref<DocumentRecord['status']>()
const loading = ref(false)
const uploading = ref(false)
const processingId = ref<string>()
const deletingId = ref<string>()
const bulkActionLoading = ref(false)
const selectedRowKeys = ref<string[]>([])
const chunks = ref<DocumentChunkRecord[]>([])
const chunksLoading = ref(false)
const chunksOpen = ref(false)
const chunkDocumentName = ref('')
const uploadAccept = __ALLOWED_DOCUMENT_EXTENSIONS__
const uploadHint = `上传文档，单个文件不超过 ${__MAX_UPLOAD_SIZE_MB__} MB`
const pagination = reactive({
  page: 1,
  page_size: __DOCUMENT_LIST_DEFAULT_PAGE_SIZE__,
  total: 0,
})

const columns = [
  { title: '序号', key: 'index', width: 72, align: 'center' },
  { title: '文件名', dataIndex: 'original_name', key: 'original_name' },
  { title: '大小', dataIndex: 'file_size', key: 'file_size', width: 110 },
  { title: '状态', dataIndex: 'status', key: 'status', width: 100 },
  { title: '处理结果', key: 'statistics', width: 190 },
  { title: '上传时间', dataIndex: 'created_at', key: 'created_at', width: 180 },
  { title: '操作', key: 'actions', width: 160, fixed: 'right' },
]

const statusDisplay: Record<DocumentRecord['status'], { color: string, text: string }> = {
  uploaded: { color: 'default', text: '待处理' },
  processing: { color: 'processing', text: '解析中' },
  indexing: { color: 'processing', text: '入库中' },
  ready: { color: 'success', text: '已入库' },
  failed: { color: 'error', text: '失败' },
}

const statusOptions = Object.entries(statusDisplay).map(([value, item]) => ({
  value,
  label: item.text,
}))

const tablePagination = computed<TablePaginationConfig>(() => ({
  current: pagination.page,
  pageSize: pagination.page_size,
  total: pagination.total,
  pageSizeOptions: __DOCUMENT_LIST_PAGE_SIZE_OPTIONS__.map(String),
  showSizeChanger: true,
  showTotal: total => `共 ${total} 条`,
}))

const rowSelection = computed<TableProps['rowSelection']>(() => ({
  selectedRowKeys: selectedRowKeys.value,
  preserveSelectedRowKeys: true,
  onChange: keys => {
    selectedRowKeys.value = keys.map(String)
  },
}))

const selectedKnowledgeBase = computed(() =>
  knowledgeBases.value.find(item => item.id === selectedKnowledgeBaseId.value),
)

function displayStatus(status: DocumentRecord['status']) {
  return statusDisplay[status]
}

function errorMessage(error: unknown) {
  if (axios.isAxiosError(error)) return error.response?.data?.detail ?? error.message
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
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  }).format(new Date(value))
}

async function loadKnowledgeBases() {
  const { data } = await api.get<KnowledgeBaseRecord[]>('/knowledge-bases')
  knowledgeBases.value = data
  if (!selectedKnowledgeBaseId.value && data.length) selectedKnowledgeBaseId.value = data[0].id
}

async function loadDocuments() {
  if (!selectedKnowledgeBaseId.value) {
    documents.value = []
    pagination.total = 0
    return
  }
  loading.value = true
  try {
    const { data } = await api.get<DocumentListResponse>('/documents', {
      params: {
        knowledge_base_id: selectedKnowledgeBaseId.value,
        page: pagination.page,
        page_size: pagination.page_size,
        keyword: keyword.value.trim() || undefined,
        status: statusFilter.value,
      },
    })
    documents.value = data.items
    Object.assign(pagination, data.pagination)
    selectedRowKeys.value = selectedRowKeys.value.filter(id =>
      data.items.some(document => document.id === id),
    )
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    loading.value = false
  }
}

function reloadFromFirstPage() {
  pagination.page = 1
  void loadDocuments()
}

function handleSearch(value: string) {
  keyword.value = value.trim()
  reloadFromFirstPage()
}

function handleTableChange(nextPagination: TablePaginationConfig) {
  pagination.page = nextPagination.current || 1
  pagination.page_size = nextPagination.pageSize || pagination.page_size
  void loadDocuments()
}

const uploadDocument: UploadProps['customRequest'] = async (options) => {
  if (typeof options.file === 'string' || !selectedKnowledgeBaseId.value) {
    const uploadError = new Error('请先选择知识库。')
    options.onError?.(uploadError)
    void message.error(uploadError.message)
    return
  }
  const formData = new FormData()
  formData.append('file', options.file)
  formData.append('knowledge_base_id', selectedKnowledgeBaseId.value)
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
    void message.success(`${data.original_name} 已上传到 ${selectedKnowledgeBase.value?.name}`)
    pagination.page = 1
    await loadDocuments()
  } catch (error) {
    const uploadError = new Error(errorMessage(error))
    options.onError?.(uploadError)
    void message.error(uploadError.message)
  } finally {
    uploading.value = false
  }
}

async function processItem(document: DocumentRecord) {
  processingId.value = document.id
  try {
    await api.post(`/documents/${document.id}/process`, undefined, {
      timeout: __FRONTEND_DOCUMENT_PROCESS_TIMEOUT_MS__,
    })
    void message.success(`${document.original_name} 已完成入库`)
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    processingId.value = undefined
    await loadDocuments()
  }
}

async function removeItem(document: DocumentRecord) {
  deletingId.value = document.id
  try {
    await api.delete(`/documents/${document.id}`)
    selectedRowKeys.value = selectedRowKeys.value.filter(id => id !== document.id)
    void message.success(`${document.original_name} 已删除`)
    await loadDocuments()
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    deletingId.value = undefined
  }
}

async function processSelected() {
  if (!selectedRowKeys.value.length) {
    void message.warning('请先选择文档')
    return
  }
  bulkActionLoading.value = true
  let successCount = 0
  try {
    for (const documentId of selectedRowKeys.value) {
      try {
        await api.post(`/documents/${documentId}/process`, undefined, {
          timeout: __FRONTEND_DOCUMENT_PROCESS_TIMEOUT_MS__,
        })
        successCount += 1
      } catch {
        // 继续处理其他已选文档，结束后统一提示数量。
      }
    }
    const failedCount = selectedRowKeys.value.length - successCount
    if (successCount) void message.success(`已完成 ${successCount} 份文档入库`)
    if (failedCount) void message.error(`${failedCount} 份文档处理失败`)
    selectedRowKeys.value = []
    await loadDocuments()
  } finally {
    bulkActionLoading.value = false
  }
}

async function deleteSelected() {
  if (!selectedRowKeys.value.length) {
    void message.warning('请先选择文档')
    return
  }
  bulkActionLoading.value = true
  try {
    const results = await Promise.allSettled(
      selectedRowKeys.value.map(documentId => api.delete(`/documents/${documentId}`)),
    )
    const successCount = results.filter(result => result.status === 'fulfilled').length
    const failedCount = results.length - successCount
    if (successCount) void message.success(`已删除 ${successCount} 份文档`)
    if (failedCount) void message.error(`${failedCount} 份文档删除失败`)
    selectedRowKeys.value = []
    pagination.page = 1
    await loadDocuments()
  } finally {
    bulkActionLoading.value = false
  }
}

function handleBulkAction({ key }: { key: string | number }) {
  if (key === 'process') {
    void processSelected()
    return
  }
  if (key === 'delete') {
    Modal.confirm({
      title: `确认删除选中的 ${selectedRowKeys.value.length} 份文档？`,
      content: '文档、知识点、向量和原文件将被同步删除。',
      okText: '删除',
      okType: 'danger',
      cancelText: '取消',
      onOk: deleteSelected,
    })
  }
}

const bulkMenuClick: MenuProps['onClick'] = event => handleBulkAction(event)

async function showChunks(document: DocumentRecord) {
  chunkDocumentName.value = document.original_name
  chunksOpen.value = true
  chunksLoading.value = true
  try {
    const { data } = await api.get<DocumentChunkRecord[]>(`/documents/${document.id}/chunks`)
    chunks.value = data
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    chunksLoading.value = false
  }
}

onMounted(async () => {
  try {
    await loadKnowledgeBases()
    await loadDocuments()
  } catch (error) {
    void message.error(errorMessage(error))
  }
})
</script>

<template>
  <section class="page page-workspace documents-workspace">
    <div class="document-list">
      <div class="document-table-toolbar">
        <div class="document-table-actions">
          <a-tooltip :title="uploadHint">
            <a-upload
              name="file"
              :accept="uploadAccept"
              :custom-request="uploadDocument"
              :disabled="uploading || !selectedKnowledgeBaseId"
              :show-upload-list="false"
            >
              <a-button type="primary" :loading="uploading" :disabled="!selectedKnowledgeBaseId">
                <template #icon><UploadOutlined /></template>
                上传文档
              </a-button>
            </a-upload>
          </a-tooltip>
          <span v-if="selectedRowKeys.length" class="selection-count">
            已选择 {{ selectedRowKeys.length }} 项
          </span>
          <a-dropdown :disabled="!selectedRowKeys.length || bulkActionLoading">
            <a-button :disabled="!selectedRowKeys.length" :loading="bulkActionLoading">
              动作
              <DownOutlined />
            </a-button>
            <template #overlay>
              <a-menu @click="bulkMenuClick">
                <a-menu-item key="process">入库</a-menu-item>
                <a-menu-divider />
                <a-menu-item key="delete" danger>删除</a-menu-item>
              </a-menu>
            </template>
          </a-dropdown>
        </div>

        <div class="document-table-filters">
          <a-select
            v-model:value="selectedKnowledgeBaseId"
            class="knowledge-base-select"
            placeholder="请选择知识库"
            :options="knowledgeBases.map(item => ({ value: item.id, label: item.name }))"
            @change="reloadFromFirstPage"
          />
          <a-select
            v-model:value="statusFilter"
            class="document-status-select"
            placeholder="全部状态"
            allow-clear
            :options="statusOptions"
            @change="reloadFromFirstPage"
          />
          <a-input-search
            v-model:value="keyword"
            class="document-search"
            allow-clear
            placeholder="搜索文件名"
            @search="handleSearch"
          />
        </div>
      </div>

      <a-table
        row-key="id"
        :columns="columns"
        :data-source="documents"
        :loading="loading"
        :pagination="tablePagination"
        :row-selection="rowSelection"
        :scroll="{ x: 1200 }"
        @change="handleTableChange"
      >
        <template #bodyCell="{ column, record, index }">
          <template v-if="column.key === 'index'">
            {{ (pagination.page - 1) * pagination.page_size + index + 1 }}
          </template>
          <template v-else-if="column.key === 'file_size'">{{ formatFileSize(record.file_size) }}</template>
          <template v-else-if="column.key === 'status'">
            <a-tooltip :title="record.error_message || undefined">
              <a-tag :color="displayStatus(record.status).color">{{ displayStatus(record.status).text }}</a-tag>
            </a-tooltip>
          </template>
          <template v-else-if="column.key === 'statistics'">
            <span v-if="record.status === 'ready'">
              {{ record.total_page_count }} 页 / OCR {{ record.ocr_page_count }} 页 / {{ record.chunk_count }} 片
            </span>
            <span v-else>-</span>
          </template>
          <template v-else-if="column.key === 'created_at'">{{ formatDate(record.created_at) }}</template>
          <template v-else-if="column.key === 'actions'">
            <a-space>
              <a-tooltip :title="record.status === 'ready' ? '重新处理' : '解析并入库'">
                <a-button
                  type="text"
                  :loading="processingId === record.id"
                  :disabled="Boolean(processingId) || bulkActionLoading"
                  aria-label="解析并入库"
                  @click="processItem(record)"
                ><template #icon><PlayCircleOutlined /></template></a-button>
              </a-tooltip>
              <a-tooltip title="查看切片">
                <a-button
                  type="text"
                  :disabled="record.chunk_count === 0"
                  aria-label="查看切片"
                  @click="showChunks(record)"
                ><template #icon><EyeOutlined /></template></a-button>
              </a-tooltip>
              <a-popconfirm title="确认删除该文档？" @confirm="removeItem(record)">
                <a-tooltip title="删除文档">
                  <a-button
                    type="text"
                    danger
                    :loading="deletingId === record.id"
                    :disabled="record.status === 'processing' || record.status === 'indexing'"
                    aria-label="删除文档"
                  ><template #icon><DeleteOutlined /></template></a-button>
                </a-tooltip>
              </a-popconfirm>
            </a-space>
          </template>
        </template>
        <template #emptyText><a-empty description="暂无文档" /></template>
      </a-table>
    </div>

    <a-drawer v-model:open="chunksOpen" :title="chunkDocumentName" width="min(720px, 92vw)">
      <a-spin :spinning="chunksLoading">
        <div v-if="chunks.length" class="chunk-list">
          <article v-for="chunk in chunks" :key="chunk.id" class="chunk-item">
            <div class="chunk-meta">知识点 {{ chunk.chunk_index + 1 }} · 第 {{ chunk.page_number }} 页</div>
            <pre>{{ chunk.content }}</pre>
          </article>
        </div>
        <a-empty v-else description="暂无切片" />
      </a-spin>
    </a-drawer>
  </section>
</template>
