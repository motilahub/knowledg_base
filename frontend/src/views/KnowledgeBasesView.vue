<script setup lang="ts">
import DeleteOutlined from '@ant-design/icons-vue/DeleteOutlined'
import DownOutlined from '@ant-design/icons-vue/DownOutlined'
import FolderOpenOutlined from '@ant-design/icons-vue/FolderOpenOutlined'
import PlusOutlined from '@ant-design/icons-vue/PlusOutlined'
import axios from 'axios'
import { message, Modal } from 'ant-design-vue'
import type { MenuProps, TablePaginationConfig, TableProps } from 'ant-design-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { api } from '../services/api'
import type {
  KnowledgeBaseListResponse,
  KnowledgeBaseRecord,
} from '../types/knowledge-base'

const router = useRouter()
const knowledgeBases = ref<KnowledgeBaseRecord[]>([])
const keyword = ref('')
const loading = ref(false)
const saving = ref(false)
const deletingId = ref<string>()
const bulkActionLoading = ref(false)
const selectedRowKeys = ref<string[]>([])
const formOpen = ref(false)
const editingId = ref<string>()
const form = reactive({ name: '', description: '' })
const pagination = reactive({
  page: 1,
  page_size: __KNOWLEDGE_BASE_LIST_DEFAULT_PAGE_SIZE__,
  total: 0,
})

const columns = [
  { title: '序号', key: 'index', width: 72, align: 'center' },
  { title: '名称', dataIndex: 'name', key: 'name', width: 220 },
  { title: '说明', dataIndex: 'description', key: 'description' },
  { title: '文档数', dataIndex: 'document_count', key: 'document_count', width: 100 },
  { title: '更新时间', dataIndex: 'updated_at', key: 'updated_at', width: 180 },
  { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 180 },
  { title: '操作', key: 'actions', width: 110, fixed: 'right' },
]

const modalTitle = computed(() => editingId.value ? '编辑知识库' : '新建知识库')

const tablePagination = computed<TablePaginationConfig>(() => ({
  current: pagination.page,
  pageSize: pagination.page_size,
  total: pagination.total,
  pageSizeOptions: __KNOWLEDGE_BASE_LIST_PAGE_SIZE_OPTIONS__.map(String),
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
    const { data } = await api.get<KnowledgeBaseListResponse>('/knowledge-bases', {
      params: {
        page: pagination.page,
        page_size: pagination.page_size,
        keyword: keyword.value.trim() || undefined,
      },
    })
    knowledgeBases.value = data.items
    Object.assign(pagination, data.pagination)
    selectedRowKeys.value = selectedRowKeys.value.filter(id =>
      data.items.some(item => item.id === id),
    )
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    loading.value = false
  }
}

function reloadFromFirstPage() {
  pagination.page = 1
  void loadKnowledgeBases()
}

function handleSearch(value: string) {
  keyword.value = value.trim()
  reloadFromFirstPage()
}

function handleTableChange(nextPagination: TablePaginationConfig) {
  pagination.page = nextPagination.current || 1
  pagination.page_size = nextPagination.pageSize || pagination.page_size
  void loadKnowledgeBases()
}

function resetForm() {
  editingId.value = undefined
  form.name = ''
  form.description = ''
}

function openCreate() {
  resetForm()
  formOpen.value = true
}

function openEdit(record: KnowledgeBaseRecord) {
  editingId.value = record.id
  form.name = record.name
  form.description = record.description || ''
  formOpen.value = true
}

async function saveKnowledgeBase() {
  const name = form.name.trim()
  if (!name) {
    void message.warning('请输入知识库名称')
    return
  }
  saving.value = true
  try {
    const payload = {
      name,
      description: form.description.trim() || null,
    }
    if (editingId.value) {
      await api.put(`/knowledge-bases/${editingId.value}`, payload)
      void message.success('知识库已更新')
    } else {
      await api.post('/knowledge-bases', payload)
      pagination.page = 1
      void message.success('知识库创建成功')
    }
    formOpen.value = false
    resetForm()
    await loadKnowledgeBases()
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    saving.value = false
  }
}

async function removeKnowledgeBase(record: KnowledgeBaseRecord) {
  deletingId.value = record.id
  try {
    await api.delete(`/knowledge-bases/${record.id}`)
    if (knowledgeBases.value.length === 1 && pagination.page > 1) pagination.page -= 1
    void message.success(`${record.name} 已删除`)
    await loadKnowledgeBases()
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    deletingId.value = undefined
  }
}

async function removeSelected() {
  if (!selectedRowKeys.value.length) return
  bulkActionLoading.value = true
  try {
    const results = await Promise.allSettled(
      selectedRowKeys.value.map(id => api.delete(`/knowledge-bases/${id}`)),
    )
    const successCount = results.filter(result => result.status === 'fulfilled').length
    const failedCount = results.length - successCount
    if (successCount) void message.success(`已删除 ${successCount} 个知识库`)
    if (failedCount) void message.error(`${failedCount} 个知识库删除失败，含有关联文档的知识库不会被删除`)
    selectedRowKeys.value = []
    pagination.page = 1
    await loadKnowledgeBases()
  } finally {
    bulkActionLoading.value = false
  }
}

function handleBulkAction({ key }: { key: string | number }) {
  if (key !== 'delete' || !selectedRowKeys.value.length) return
  Modal.confirm({
    title: `确认删除选中的 ${selectedRowKeys.value.length} 个知识库？`,
    content: '含有关联文档的知识库会被后端拒绝删除。',
    okText: '删除',
    okType: 'danger',
    cancelText: '取消',
    onOk: removeSelected,
  })
}

const bulkMenuClick: MenuProps['onClick'] = event => handleBulkAction(event)

function customRow(record: KnowledgeBaseRecord) {
  return {
    onClick: (event: MouseEvent) => {
      if (!(event.target instanceof HTMLElement)) return
      if (
        event.target.closest(
          'button, a, input, textarea, [role="checkbox"], .ant-checkbox-wrapper, '
          + '.ant-table-selection-column, .ant-dropdown, .ant-pagination',
        )
      ) return
      openEdit(record)
    },
  }
}

function showDocuments(record: KnowledgeBaseRecord) {
  void router.push({
    name: 'documents',
    query: { knowledge_base_id: record.id },
  })
}

onMounted(loadKnowledgeBases)
</script>

<template>
  <section class="page page-workspace knowledge-bases-workspace">
    <div class="document-list">
      <div class="document-table-toolbar">
        <div class="document-table-actions">
          <a-button type="primary" @click="openCreate">
            <!-- <template #icon><PlusOutlined /></template> -->
            创建
          </a-button>
          <a-dropdown :disabled="!selectedRowKeys.length || bulkActionLoading">
            <a-button :disabled="!selectedRowKeys.length" :loading="bulkActionLoading">
              批量操作
              <DownOutlined />
            </a-button>
            <template #overlay>
              <a-menu @click="bulkMenuClick">
                <a-menu-item key="delete" danger>删除</a-menu-item>
              </a-menu>
            </template>
          </a-dropdown>
          <span v-if="selectedRowKeys.length" class="selection-count">
            已选择 {{ selectedRowKeys.length }} 项
          </span>
        </div>
        <div class="document-table-filters">
          <a-input-search
            v-model:value="keyword"
            class="knowledge-base-search"
            allow-clear
            placeholder="搜索名称或说明"
            @search="handleSearch"
          />
        </div>
      </div>

      <a-table
        row-key="id"
        :columns="columns"
        :data-source="knowledgeBases"
        :loading="loading"
        :pagination="tablePagination"
        :row-selection="rowSelection"
        :scroll="{ x: 1100 }"
        :custom-row="customRow"
        @change="handleTableChange"
      >
        <template #bodyCell="{ column, record, index }">
          <template v-if="column.key === 'index'">
            {{ (pagination.page - 1) * pagination.page_size + index + 1 }}
          </template>
          <template v-else-if="column.key === 'description'">
            <a-tooltip :title="record.description || undefined">
              <span class="knowledge-base-description">{{ record.description || '-' }}</span>
            </a-tooltip>
          </template>
          <template v-else-if="column.key === 'document_count'">
            <a-button type="link" size="small" @click="showDocuments(record)">
              {{ record.document_count }}
            </a-button>
          </template>
          <template v-else-if="column.key === 'updated_at'">{{ formatDate(record.updated_at) }}</template>
          <template v-else-if="column.key === 'created_at'">{{ formatDate(record.created_at) }}</template>
          <template v-else-if="column.key === 'actions'">
            <a-space>
              <a-tooltip title="查看关联文档">
                <a-button type="text" aria-label="查看关联文档" @click="showDocuments(record)">
                  <template #icon><FolderOpenOutlined /></template>
                </a-button>
              </a-tooltip>
              <a-popconfirm
                :title="record.document_count ? '知识库中仍有文档，不能删除' : '确认删除该知识库？'"
                :disabled="Boolean(record.document_count)"
                @confirm="removeKnowledgeBase(record)"
              >
                <a-tooltip :title="record.document_count ? '请先删除或转移关联文档' : '删除知识库'">
                  <a-button
                    type="text"
                    danger
                    :loading="deletingId === record.id"
                    :disabled="Boolean(record.document_count)"
                    aria-label="删除知识库"
                  >
                    <template #icon><DeleteOutlined /></template>
                  </a-button>
                </a-tooltip>
              </a-popconfirm>
            </a-space>
          </template>
        </template>
        <template #emptyText><a-empty description="暂无知识库" /></template>
      </a-table>
    </div>

    <a-drawer
      v-model:open="formOpen"
      :title="modalTitle"
      width="min(560px, 92vw)"
      @close="resetForm"
    >
      <template #footer>
        <a-space>
          <a-button @click="formOpen = false">取消</a-button>
          <a-button type="primary" :loading="saving" @click="saveKnowledgeBase">
            {{ editingId ? '保存' : '创建' }}
          </a-button>
        </a-space>
      </template>
      <a-form layout="vertical">
        <a-form-item label="名称" required>
          <a-input v-model:value="form.name" :maxlength="255" placeholder="请输入知识库名称" />
        </a-form-item>
        <a-form-item label="说明">
          <a-textarea
            v-model:value="form.description"
            :maxlength="1000"
            :rows="4"
            placeholder="请输入知识库说明"
          />
        </a-form-item>
      </a-form>
    </a-drawer>
  </section>
</template>
