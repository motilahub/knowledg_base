<script setup lang="ts">
import FileSearchOutlined from '@ant-design/icons-vue/FileSearchOutlined'
import PlusOutlined from '@ant-design/icons-vue/PlusOutlined'
import RobotOutlined from '@ant-design/icons-vue/RobotOutlined'
import SendOutlined from '@ant-design/icons-vue/SendOutlined'
import UserOutlined from '@ant-design/icons-vue/UserOutlined'
import axios from 'axios'
import { message } from 'ant-design-vue'
import { nextTick, onMounted, ref } from 'vue'

import { api } from '../services/api'
import type { KnowledgeBaseRecord } from '../types/knowledge-base'
import type { RagAnswerResponse, RagCitation, RagScoreSummary } from '../types/rag'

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
const messages = ref<ConversationMessage[]>([])
const draft = ref('')
const answering = ref(false)
const conversationElement = ref<HTMLElement>()
const activeCitations = ref<RagCitation[]>([])
const activeEvaluation = ref<RagScoreSummary>()
const citationDrawerOpen = ref(false)
const selectedCitation = ref<RagCitation>()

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

async function loadKnowledgeBases() {
  try {
    const { data } = await api.get<KnowledgeBaseRecord[]>('/knowledge-bases/options')
    knowledgeBases.value = data
    if (!selectedKnowledgeBaseId.value && data.length) {
      selectedKnowledgeBaseId.value = data[0].id
    }
  } catch (error) {
    void message.error(errorMessage(error))
  }
}

function newConversation() {
  messages.value = []
  activeCitations.value = []
  activeEvaluation.value = undefined
  selectedCitation.value = undefined
  draft.value = ''
}

function handleKnowledgeBaseChange() {
  newConversation()
}

async function scrollToBottom() {
  await nextTick()
  const element = conversationElement.value
  if (element) element.scrollTop = element.scrollHeight
}

async function sendMessage() {
  const query = draft.value.trim()
  if (!query || answering.value) return
  if (!selectedKnowledgeBaseId.value) {
    void message.warning('请先选择知识库')
    return
  }

  const history = messages.value.slice(-__RAG_HISTORY_MAX_MESSAGES__).map(item => ({
    role: item.role,
    content: item.content,
  }))
  messages.value.push({
    id: crypto.randomUUID(),
    role: 'user',
    content: query,
  })
  draft.value = ''
  answering.value = true
  await scrollToBottom()
  try {
    const { data } = await api.post<RagAnswerResponse>(
      '/rag/answer',
      {
        knowledge_base_id: selectedKnowledgeBaseId.value,
        query,
        history,
      },
      { timeout: __FRONTEND_RAG_TIMEOUT_MS__ },
    )
    messages.value.push({
      id: crypto.randomUUID(),
      role: 'assistant',
      content: data.answer,
      citations: data.citations,
      evaluation: data.evaluation,
      model: data.model,
    })
    activeCitations.value = data.citations
    activeEvaluation.value = data.evaluation
  } catch (error) {
    messages.value.push({
      id: crypto.randomUUID(),
      role: 'assistant',
      content: `请求失败：${errorMessage(error)}`,
    })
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
      <div class="rag-toolbar">
        <div class="rag-toolbar-leading">
          <a-select
            v-model:value="selectedKnowledgeBaseId"
            class="rag-knowledge-select"
            placeholder="选择知识库"
            :options="knowledgeBases.map(item => ({ label: item.name, value: item.id }))"
            @change="handleKnowledgeBaseChange"
          />
          <span class="rag-session-status">
            {{ answering ? '正在生成' : '就绪' }}
          </span>
        </div>
        <a-tooltip title="新对话">
          <a-button aria-label="新对话" @click="newConversation">
            <template #icon><PlusOutlined /></template>
          </a-button>
        </a-tooltip>
      </div>

      <div class="rag-main">
        <div class="rag-conversation-pane">
          <div ref="conversationElement" class="rag-messages">
            <div v-if="!messages.length" class="rag-empty-state">
              <RobotOutlined />
              <span>开始对话</span>
            </div>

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

          <div class="rag-composer">
            <a-textarea
              v-model:value="draft"
              :auto-size="{ minRows: 1, maxRows: 5 }"
              :disabled="answering"
              placeholder="输入问题"
              @keydown="handleComposerKeydown"
            />
            <a-tooltip title="发送">
              <a-button
                type="primary"
                class="rag-send-button"
                :loading="answering"
                :disabled="!draft.trim() || !selectedKnowledgeBaseId"
                aria-label="发送问题"
                @click="sendMessage"
              >
                <template #icon><SendOutlined /></template>
              </a-button>
            </a-tooltip>
          </div>
        </div>

        <aside class="rag-evidence-pane">
          <div class="rag-evidence-header">
            <div>
              <strong>引用来源</strong>
              <span>{{ activeCitations.length }} 条</span>
            </div>
            <a-tag v-if="activeEvaluation" :color="confidenceDisplay[activeEvaluation.confidence].color">
              {{ percentage(activeEvaluation.max_relevance_score) }}
            </a-tag>
          </div>
          <div v-if="activeCitations.length" class="rag-source-list">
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
          <a-empty v-else :image="undefined" description="暂无引用" />
        </aside>
      </div>
    </div>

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
