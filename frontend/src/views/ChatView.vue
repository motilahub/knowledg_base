<script setup lang="ts">
import DeleteOutlined from '@ant-design/icons-vue/DeleteOutlined'
import FileSearchOutlined from '@ant-design/icons-vue/FileSearchOutlined'
import HistoryOutlined from '@ant-design/icons-vue/HistoryOutlined'
import LeftOutlined from '@ant-design/icons-vue/LeftOutlined'
import MenuFoldOutlined from '@ant-design/icons-vue/MenuFoldOutlined'
import MenuUnfoldOutlined from '@ant-design/icons-vue/MenuUnfoldOutlined'
import PlusOutlined from '@ant-design/icons-vue/PlusOutlined'
import RightOutlined from '@ant-design/icons-vue/RightOutlined'
import RobotOutlined from '@ant-design/icons-vue/RobotOutlined'
import SendOutlined from '@ant-design/icons-vue/SendOutlined'
import UserOutlined from '@ant-design/icons-vue/UserOutlined'
import axios from 'axios'
import { message } from 'ant-design-vue'
import { nextTick, onMounted, ref } from 'vue'

import { api } from '../services/api'
import type { KnowledgeBaseRecord } from '../types/knowledge-base'
import type {
  RagCitation,
  RagConversationAnswerResponse,
  RagConversationDetail,
  RagConversationSummary,
  RagScoreSummary,
} from '../types/rag'

interface ConversationMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: RagCitation[]
  evaluation?: RagScoreSummary
  model?: string
}

const knowledgeBases = ref<KnowledgeBaseRecord[]>([])
const selectedKnowledgeBaseId = ref<string>()
const conversations = ref<RagConversationSummary[]>([])
const activeConversationId = ref<string>()
const historyCollapsed = ref(false)
const evidenceCollapsed = ref(false)
const historyDrawerOpen = ref(false)
const historyLoading = ref(false)
const conversationLoading = ref(false)
const messages = ref<ConversationMessage[]>([])
const draft = ref('')
const answering = ref(false)
const conversationElement = ref<HTMLElement>()
const activeCitations = ref<RagCitation[]>([])
const activeEvaluation = ref<RagScoreSummary>()
const citationDrawerOpen = ref(false)
const selectedCitation = ref<RagCitation>()

const dateTimeFormatter = new Intl.DateTimeFormat('zh-CN', {
  timeZone: __APP_TIMEZONE__,
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
})

const confidenceDisplay = {
  high: { text: '高', color: 'green' },
  medium: { text: '中', color: 'blue' },
  low: { text: '低', color: 'orange' },
  none: { text: '无', color: 'default' },
} as const

function errorMessage(error: unknown) {
  if (axios.isAxiosError(error)) return error.response?.data?.detail ?? error.message
  return error instanceof Error ? error.message : '请求失败'
}

function formatDateTime(value: string) {
  return dateTimeFormatter.format(new Date(value))
}

async function loadConversations() {
  const knowledgeBaseId = selectedKnowledgeBaseId.value
  if (!knowledgeBaseId) {
    conversations.value = []
    return
  }
  historyLoading.value = true
  try {
    const { data } = await api.get<RagConversationSummary[]>('/rag/conversations', {
      params: { knowledge_base_id: knowledgeBaseId },
    })
    if (selectedKnowledgeBaseId.value === knowledgeBaseId) conversations.value = data
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    historyLoading.value = false
  }
}

async function loadKnowledgeBases() {
  try {
    const { data } = await api.get<KnowledgeBaseRecord[]>('/knowledge-bases/options')
    knowledgeBases.value = data
    if (!selectedKnowledgeBaseId.value && data.length) {
      selectedKnowledgeBaseId.value = data[0].id
    }
    await loadConversations()
  } catch (error) {
    void message.error(errorMessage(error))
  }
}

function clearConversation() {
  activeConversationId.value = undefined
  messages.value = []
  activeCitations.value = []
  activeEvaluation.value = undefined
  selectedCitation.value = undefined
  draft.value = ''
}

function newConversation() {
  clearConversation()
  historyDrawerOpen.value = false
}

async function handleKnowledgeBaseChange() {
  clearConversation()
  await loadConversations()
}

async function selectConversation(conversationId: string) {
  if (answering.value || conversationId === activeConversationId.value) {
    historyDrawerOpen.value = false
    return
  }
  conversationLoading.value = true
  try {
    const { data } = await api.get<RagConversationDetail>(
      `/rag/conversations/${conversationId}`,
    )
    selectedKnowledgeBaseId.value = data.knowledge_base_id
    activeConversationId.value = data.id
    messages.value = data.messages.map(item => ({
      id: item.id,
      role: item.role,
      content: item.content,
      citations: item.citations,
      evaluation: item.evaluation ?? undefined,
      model: item.model ?? undefined,
    }))
    const latestAssistant = [...data.messages].reverse().find(item => item.role === 'assistant')
    activeCitations.value = latestAssistant?.citations ?? []
    activeEvaluation.value = latestAssistant?.evaluation ?? undefined
    historyDrawerOpen.value = false
    await scrollToBottom()
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    conversationLoading.value = false
  }
}

async function deleteConversation(conversationId: string) {
  try {
    await api.delete(`/rag/conversations/${conversationId}`)
    if (activeConversationId.value === conversationId) clearConversation()
    await loadConversations()
    void message.success('对话已删除')
  } catch (error) {
    void message.error(errorMessage(error))
  }
}

async function scrollToBottom() {
  await nextTick()
  const element = conversationElement.value
  if (element) element.scrollTop = element.scrollHeight
}

async function ensureConversation() {
  if (activeConversationId.value) return activeConversationId.value
  const { data } = await api.post<RagConversationSummary>('/rag/conversations', {
    knowledge_base_id: selectedKnowledgeBaseId.value,
  })
  activeConversationId.value = data.id
  conversations.value = [data, ...conversations.value]
  return data.id
}

async function sendMessage() {
  const query = draft.value.trim()
  if (!query || answering.value) return
  if (!selectedKnowledgeBaseId.value) {
    void message.warning('请先选择知识库')
    return
  }

  const temporaryUserId = crypto.randomUUID()
  messages.value.push({ id: temporaryUserId, role: 'user', content: query })
  draft.value = ''
  answering.value = true
  await scrollToBottom()
  try {
    const conversationId = await ensureConversation()
    const { data } = await api.post<RagConversationAnswerResponse>(
      `/rag/conversations/${conversationId}/answer`,
      { query },
      { timeout: __FRONTEND_RAG_TIMEOUT_MS__ },
    )
    const userMessage = messages.value.find(item => item.id === temporaryUserId)
    if (userMessage) userMessage.id = data.user_message_id
    messages.value.push({
      id: data.assistant_message_id,
      role: 'assistant',
      content: data.answer,
      citations: data.citations,
      evaluation: data.evaluation,
      model: data.model,
    })
    activeCitations.value = data.citations
    activeEvaluation.value = data.evaluation
    await loadConversations()
  } catch (error) {
    messages.value.push({
      id: crypto.randomUUID(),
      role: 'assistant',
      content: `请求失败：${errorMessage(error)}`,
    })
    await loadConversations()
  } finally {
    answering.value = false
    await scrollToBottom()
  }
}

function handleComposerKeydown(event: KeyboardEvent) {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return
  event.preventDefault()
  void sendMessage()
}

function showCitation(citation: RagCitation) {
  selectedCitation.value = citation
  citationDrawerOpen.value = true
}

function percentage(value: number) {
  return `${Math.round(value * 100)}%`
}

onMounted(loadKnowledgeBases)
</script>

<template>
  <section class="page page-workspace rag-workspace">
    <div class="rag-shell">
      <div
        class="rag-main"
        :class="{
          'rag-history-collapsed': historyCollapsed,
          'rag-evidence-collapsed': evidenceCollapsed,
        }"
      >
        <aside class="rag-history-pane">
          <div class="rag-history-header">
            <strong v-if="!historyCollapsed">历史对话</strong>
            <a-tooltip :title="historyCollapsed ? '展开历史' : '收起历史'">
              <a-button
                type="text"
                :aria-label="historyCollapsed ? '展开历史' : '收起历史'"
                @click="historyCollapsed = !historyCollapsed"
              >
                <template #icon>
                  <MenuUnfoldOutlined v-if="historyCollapsed" />
                  <MenuFoldOutlined v-else />
                </template>
              </a-button>
            </a-tooltip>
          </div>
          <div v-if="!historyCollapsed" class="rag-history-body">
            <a-button type="primary" block class="rag-new-conversation" @click="newConversation">
              <template #icon><PlusOutlined /></template>
              新会话
            </a-button>
            <div class="rag-history-list">
              <a-spin :spinning="historyLoading">
              <div
                v-for="item in conversations"
                :key="item.id"
                class="rag-history-item"
                :class="{ active: item.id === activeConversationId }"
                role="button"
                tabindex="0"
                @click="selectConversation(item.id)"
                @keydown.enter="selectConversation(item.id)"
              >
                <div>
                  <strong>{{ item.title }}</strong>
                  <span>{{ item.message_count }} 条消息 · {{ formatDateTime(item.updated_at) }}</span>
                </div>
                <a-popconfirm
                  title="确认删除该对话？"
                  ok-text="删除"
                  cancel-text="取消"
                  @confirm="deleteConversation(item.id)"
                >
                  <a-tooltip title="删除对话">
                    <a-button type="text" danger aria-label="删除对话" @click.stop>
                      <template #icon><DeleteOutlined /></template>
                    </a-button>
                  </a-tooltip>
                </a-popconfirm>
              </div>
              <a-empty v-if="!historyLoading && !conversations.length" description="暂无历史对话" />
              </a-spin>
            </div>
          </div>
        </aside>

        <div
          class="rag-conversation-pane"
          :class="{
            'rag-conversation-empty': !messages.length && !answering && !conversationLoading,
          }"
        >
          <div class="rag-mobile-pane-actions">
            <a-tooltip title="历史对话">
              <a-button aria-label="历史对话" @click="historyDrawerOpen = true">
                <template #icon><HistoryOutlined /></template>
              </a-button>
            </a-tooltip>
          </div>
          <div ref="conversationElement" class="rag-messages">
            <div v-if="conversationLoading" class="rag-empty-state"><a-spin /></div>

            <div
              v-for="item in messages"
              :key="item.id"
              class="rag-message-row"
              :class="`rag-message-${item.role}`"
            >
              <div class="rag-message-avatar">
                <UserOutlined v-if="item.role === 'user'" />
                <RobotOutlined v-else />
              </div>
              <div class="rag-message-content">
                <div class="rag-message-bubble">{{ item.content }}</div>
                <div v-if="item.role === 'assistant' && item.evaluation" class="rag-message-meta">
                  <a-tag :color="confidenceDisplay[item.evaluation.confidence].color">
                    相关性 {{ confidenceDisplay[item.evaluation.confidence].text }}
                    {{ percentage(item.evaluation.max_relevance_score) }}
                  </a-tag>
                  <span>{{ item.evaluation.rerank_applied ? 'Rerank' : '向量排序' }}</span>
                  <span v-if="item.model">{{ item.model }}</span>
                </div>
                <div v-if="item.citations?.length" class="rag-inline-citations">
                  <button
                    v-for="citation in item.citations"
                    :key="citation.chunk_id"
                    type="button"
                    @click="showCitation(citation)"
                  >
                    [来源{{ citation.rank }}]
                  </button>
                </div>
              </div>
            </div>

            <div v-if="answering" class="rag-message-row rag-message-assistant">
              <div class="rag-message-avatar"><RobotOutlined /></div>
              <div class="rag-message-content">
                <div class="rag-message-bubble rag-answering"><a-spin size="small" /></div>
              </div>
            </div>
          </div>

          <div class="rag-composer-shell">
            <div v-if="!messages.length && !answering" class="rag-composer-intro">
              <RobotOutlined />
              <strong>开始对话</strong>
            </div>
            <div class="rag-composer">
              <a-textarea
                v-model:value="draft"
                :auto-size="{ minRows: 1, maxRows: 6 }"
                :disabled="answering || conversationLoading"
                placeholder="输入问题"
                @keydown="handleComposerKeydown"
              />
              <div class="rag-composer-footer">
                <a-select
                  v-model:value="selectedKnowledgeBaseId"
                  class="rag-knowledge-select"
                  placeholder="选择知识库"
                  :options="knowledgeBases.map(item => ({ label: item.name, value: item.id }))"
                  @change="handleKnowledgeBaseChange"
                />
                <div class="rag-composer-submit">
                  <span class="rag-session-status">
                    {{ answering ? '正在生成' : '就绪' }}
                  </span>
                  <a-tooltip title="发送">
                    <a-button
                      type="primary"
                      shape="circle"
                      class="rag-send-button"
                      :loading="answering"
                      :disabled="!draft.trim() || !selectedKnowledgeBaseId || conversationLoading"
                      aria-label="发送问题"
                      @click="sendMessage"
                    >
                      <template #icon><SendOutlined /></template>
                    </a-button>
                  </a-tooltip>
                </div>
              </div>
            </div>
          </div>
        </div>

        <aside class="rag-evidence-pane">
          <div class="rag-evidence-header">
            <div v-if="!evidenceCollapsed">
              <strong>引用来源</strong>
              <span>{{ activeCitations.length }} 条</span>
            </div>
            <a-tag
              v-if="!evidenceCollapsed && activeEvaluation"
              :color="confidenceDisplay[activeEvaluation.confidence].color"
            >
              {{ percentage(activeEvaluation.max_relevance_score) }}
            </a-tag>
            <a-tooltip :title="evidenceCollapsed ? '展开引用' : '收起引用'">
              <a-button
                type="text"
                :aria-label="evidenceCollapsed ? '展开引用' : '收起引用'"
                @click="evidenceCollapsed = !evidenceCollapsed"
              >
                <template #icon>
                  <LeftOutlined v-if="evidenceCollapsed" />
                  <RightOutlined v-else />
                </template>
              </a-button>
            </a-tooltip>
          </div>
          <div v-if="!evidenceCollapsed && activeCitations.length" class="rag-source-list">
            <button
              v-for="citation in activeCitations"
              :key="citation.chunk_id"
              type="button"
              class="rag-source-item"
              @click="showCitation(citation)"
            >
              <span class="rag-source-rank">来源 {{ citation.rank }}</span>
              <strong>{{ citation.original_name }}</strong>
              <span>第 {{ citation.page_number }} 页 · 相关性 {{ percentage(citation.relevance_score) }}</span>
              <p>{{ citation.content }}</p>
            </button>
          </div>
          <a-empty v-else-if="!evidenceCollapsed" :image="undefined" description="暂无引用" />
        </aside>
      </div>
    </div>

    <a-drawer
      v-model:open="historyDrawerOpen"
      class="rag-history-drawer"
      placement="left"
      title="历史对话"
      width="min(320px, 88vw)"
    >
      <a-spin :spinning="historyLoading">
        <a-button type="primary" block class="rag-new-conversation" @click="newConversation">
          <template #icon><PlusOutlined /></template>
          新会话
        </a-button>
        <div class="rag-history-list rag-history-list-mobile">
          <div
            v-for="item in conversations"
            :key="item.id"
            class="rag-history-item"
            :class="{ active: item.id === activeConversationId }"
            role="button"
            tabindex="0"
            @click="selectConversation(item.id)"
            @keydown.enter="selectConversation(item.id)"
          >
            <div>
              <strong>{{ item.title }}</strong>
              <span>{{ item.message_count }} 条消息 · {{ formatDateTime(item.updated_at) }}</span>
            </div>
            <a-popconfirm
              title="确认删除该对话？"
              ok-text="删除"
              cancel-text="取消"
              @confirm="deleteConversation(item.id)"
            >
              <a-button type="text" danger aria-label="删除对话" @click.stop>
                <template #icon><DeleteOutlined /></template>
              </a-button>
            </a-popconfirm>
          </div>
          <a-empty v-if="!historyLoading && !conversations.length" description="暂无历史对话" />
        </div>
      </a-spin>
    </a-drawer>

    <a-drawer
      v-model:open="citationDrawerOpen"
      title="引用详情"
      width="min(560px, 94vw)"
    >
      <div v-if="selectedCitation" class="rag-citation-detail">
        <div class="rag-citation-title">
          <FileSearchOutlined />
          <strong>{{ selectedCitation.original_name }}</strong>
        </div>
        <a-space wrap>
          <a-tag>第 {{ selectedCitation.page_number }} 页</a-tag>
          <a-tag>知识点 {{ selectedCitation.chunk_index + 1 }}</a-tag>
          <a-tag color="blue">相关性 {{ percentage(selectedCitation.relevance_score) }}</a-tag>
          <a-tag v-if="selectedCitation.rerank_score !== null" color="green">
            Rerank {{ percentage(selectedCitation.rerank_score) }}
          </a-tag>
        </a-space>
        <pre>{{ selectedCitation.content }}</pre>
      </div>
    </a-drawer>
  </section>
</template>
