<script setup lang="ts">
import CheckOutlined from '@ant-design/icons-vue/CheckOutlined'
import CaretRightOutlined from '@ant-design/icons-vue/CaretRightOutlined'
import CloseCircleOutlined from '@ant-design/icons-vue/CloseCircleOutlined'
import DeleteOutlined from '@ant-design/icons-vue/DeleteOutlined'
import FileSearchOutlined from '@ant-design/icons-vue/FileSearchOutlined'
import HistoryOutlined from '@ant-design/icons-vue/HistoryOutlined'
import LeftOutlined from '@ant-design/icons-vue/LeftOutlined'
import LoadingOutlined from '@ant-design/icons-vue/LoadingOutlined'
import MenuFoldOutlined from '@ant-design/icons-vue/MenuFoldOutlined'
import MenuUnfoldOutlined from '@ant-design/icons-vue/MenuUnfoldOutlined'
import MinusOutlined from '@ant-design/icons-vue/MinusOutlined'
import ReloadOutlined from '@ant-design/icons-vue/ReloadOutlined'
import RightOutlined from '@ant-design/icons-vue/RightOutlined'
import RobotOutlined from '@ant-design/icons-vue/RobotOutlined'
import SendOutlined from '@ant-design/icons-vue/SendOutlined'
import UserOutlined from '@ant-design/icons-vue/UserOutlined'
import axios from 'axios'
import { message } from 'ant-design-vue'
import { nextTick, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import assistantAvatar from '../images/head_img.gif'
import { api } from '../services/api'
import { streamConversationAnswer } from '../services/rag-stream'
import type { KnowledgeBaseRecord } from '../types/knowledge-base'
import type {
  RagAnswerProgress,
  RagCitation,
  RagConversationDetail,
  RagConversationSummary,
  RagRecommendedQuestion,
  RagQueryAnalysis,
  RagScopeAssessment,
  RagScoreSummary,
  RagStageDetail,
} from '../types/rag'

interface ConversationMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: RagCitation[]
  evaluation?: RagScoreSummary
  queryAnalysis?: RagQueryAnalysis
  scopeAssessment?: RagScopeAssessment
  processFailure?: {
    failedStep: number
    total: number
    label: string
    detail: string
    stageDetails: Record<number, string>
  }
  model?: string
}

const route = useRoute()
const knowledgeBases = ref<KnowledgeBaseRecord[]>([])
const selectedKnowledgeBaseId = ref<string>()
const conversations = ref<RagConversationSummary[]>([])
const recommendedQuestions = ref<RagRecommendedQuestion[]>([])
const activeConversationId = ref<string>()
const historyCollapsed = ref(false)
const evidenceCollapsed = ref(false)
const historyDrawerOpen = ref(false)
const historyLoading = ref(false)
const recommendationsLoading = ref(false)
const conversationLoading = ref(false)
const messages = ref<ConversationMessage[]>([])
const draft = ref('')
const answering = ref(false)
const answerProgress = ref<RagAnswerProgress>()
const activeQueryAnalysis = ref<RagQueryAnalysis>()
const activeScopeAssessment = ref<RagScopeAssessment>()
const activeStageDetails = ref<Record<number, string>>({})
const streamingAnswer = ref('')
const openProcessIds = ref<Set<string>>(new Set())
const collapsedStageDetailKeys = ref<Set<string>>(new Set())
const conversationElement = ref<HTMLElement>()
const activeCitations = ref<RagCitation[]>([])
const activeEvaluation = ref<RagScoreSummary>()
const citationDrawerOpen = ref(false)
const selectedCitation = ref<RagCitation>()

const answerStages = ['范围判断', '语义理解', '向量召回', 'Rerank重排', '生成回答', '完成']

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

async function loadRecommendations() {
  const knowledgeBaseId = selectedKnowledgeBaseId.value
  if (!knowledgeBaseId) {
    recommendedQuestions.value = []
    return
  }
  recommendationsLoading.value = true
  try {
    const { data } = await api.get<RagRecommendedQuestion[]>('/rag/recommendations', {
      params: { knowledge_base_id: knowledgeBaseId },
    })
    if (selectedKnowledgeBaseId.value === knowledgeBaseId) {
      recommendedQuestions.value = data
    }
  } catch (error) {
    void message.error(errorMessage(error))
  } finally {
    recommendationsLoading.value = false
  }
}

async function loadKnowledgeBases() {
  try {
    const { data } = await api.get<KnowledgeBaseRecord[]>('/knowledge-bases/options')
    knowledgeBases.value = data
    if (!selectedKnowledgeBaseId.value && data.length) {
      selectedKnowledgeBaseId.value = data[0].id
    }
    await Promise.all([loadConversations(), loadRecommendations()])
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
  answerProgress.value = undefined
  activeQueryAnalysis.value = undefined
  activeScopeAssessment.value = undefined
  activeStageDetails.value = {}
  streamingAnswer.value = ''
  openProcessIds.value = new Set()
  collapsedStageDetailKeys.value = new Set()
  draft.value = ''
}

function newConversation() {
  if (answering.value) {
    void message.warning('请等待当前回答完成')
    return
  }
  clearConversation()
  historyDrawerOpen.value = false
  void loadRecommendations()
}

async function handleKnowledgeBaseChange() {
  clearConversation()
  await Promise.all([loadConversations(), loadRecommendations()])
}

async function selectConversation(conversationId: string) {
  if (answering.value || conversationId === activeConversationId.value) {
    historyDrawerOpen.value = false
    return
  }
  conversationLoading.value = true
  answerProgress.value = undefined
  streamingAnswer.value = ''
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
      queryAnalysis: item.query_analysis ?? undefined,
      scopeAssessment: item.scope_assessment ?? undefined,
      model: item.model ?? undefined,
    }))
    openProcessIds.value = new Set()
    collapsedStageDetailKeys.value = new Set()
    const latestAssistant = [...data.messages].reverse().find(item => item.role === 'assistant')
    activeCitations.value = latestAssistant?.citations ?? []
    activeEvaluation.value = latestAssistant?.scope_assessment?.in_scope === false
      ? undefined
      : latestAssistant?.evaluation ?? undefined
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

async function sendMessage(question?: string) {
  const query = (question ?? draft.value).trim()
  if (!query || answering.value) return
  if (!selectedKnowledgeBaseId.value) {
    void message.warning('请先选择知识库')
    return
  }

  const temporaryUserId = crypto.randomUUID()
  messages.value.push({ id: temporaryUserId, role: 'user', content: query })
  draft.value = ''
  answering.value = true
  streamingAnswer.value = ''
  activeQueryAnalysis.value = undefined
  activeScopeAssessment.value = undefined
  activeStageDetails.value = {}
  collapsedStageDetailKeys.value = new Set(
    [...collapsedStageDetailKeys.value].filter(key => !key.startsWith('active:')),
  )
  answerProgress.value = {
    step: 1,
    total: answerStages.length,
    label: '正在判断知识库范围',
    status: 'active',
    percent: 0,
  }
  await scrollToBottom()
  try {
    const conversationId = await ensureConversation()
    const data = await streamConversationAnswer(conversationId, query, {
      onProgress(progress) {
        answerProgress.value = progress
        void scrollToBottom()
      },
      onQueryAnalysis(analysis) {
        activeQueryAnalysis.value = analysis
        void scrollToBottom()
      },
      onScopeAssessment(assessment) {
        activeScopeAssessment.value = assessment
        void scrollToBottom()
      },
      onStageDetail(stageDetail: RagStageDetail) {
        activeStageDetails.value = {
          ...activeStageDetails.value,
          [stageDetail.step]: stageDetail.detail,
        }
        void scrollToBottom()
      },
      onDelta(content) {
        streamingAnswer.value += content
        void scrollToBottom()
      },
    })
    const userMessage = messages.value.find(item => item.id === temporaryUserId)
    if (userMessage) userMessage.id = data.user_message_id
    setProcessOpen(data.assistant_message_id, true)
    messages.value.push({
      id: data.assistant_message_id,
      role: 'assistant',
      content: data.answer,
      citations: data.citations,
      evaluation: data.evaluation,
      queryAnalysis: data.query_analysis ?? undefined,
      scopeAssessment: data.scope_assessment ?? undefined,
      model: data.model,
    })
    answering.value = false
    answerProgress.value = undefined
    activeQueryAnalysis.value = undefined
    activeScopeAssessment.value = undefined
    activeStageDetails.value = {}
    streamingAnswer.value = ''
    window.setTimeout(
      () => setProcessOpen(data.assistant_message_id, false),
      __FRONTEND_RAG_PROCESS_AUTO_COLLAPSE_DELAY_MS__,
    )
    activeCitations.value = data.citations
    activeEvaluation.value = data.scope_assessment?.in_scope === false
      ? undefined
      : data.evaluation
    await Promise.all([loadConversations(), loadRecommendations()])
  } catch (error) {
    const detail = errorMessage(error)
    const errorMessageId = crypto.randomUUID()
    const failedProgress = answerProgress.value
    messages.value.push({
      id: errorMessageId,
      role: 'assistant',
      content: streamingAnswer.value
        ? `${streamingAnswer.value}\n\n回答中断：${detail}`
        : `请求失败：${detail}`,
      queryAnalysis: activeQueryAnalysis.value,
      scopeAssessment: activeScopeAssessment.value,
      processFailure: {
        failedStep: failedProgress?.step ?? 1,
        total: failedProgress?.total ?? answerStages.length,
        label: failedProgress?.label ?? '处理问题',
        detail,
        stageDetails: { ...activeStageDetails.value },
      },
    })
    setProcessOpen(errorMessageId, true)
    await loadConversations()
  } finally {
    answering.value = false
    answerProgress.value = undefined
    activeQueryAnalysis.value = undefined
    activeScopeAssessment.value = undefined
    activeStageDetails.value = {}
    streamingAnswer.value = ''
    await scrollToBottom()
  }
}

function handleComposerKeydown(event: KeyboardEvent) {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return
  event.preventDefault()
  void sendMessage()
}

function answerStageStatus(index: number) {
  const progress = answerProgress.value
  if (!progress) return 'pending'
  const stage = index + 1
  if (
    activeScopeAssessment.value?.in_scope === false
    && index >= 1
    && index <= 4
    && progress.step >= answerStages.length
  ) return 'skipped'
  if (stage < progress.step) return 'completed'
  if (stage > progress.step) return 'pending'
  return progress.status
}

function historicalStageStatus(item: ConversationMessage, index: number) {
  if (item.processFailure) {
    const stage = index + 1
    if (stage < item.processFailure.failedStep) return 'completed'
    if (stage === item.processFailure.failedStep) return 'failed'
    return 'pending'
  }
  if (item.scopeAssessment?.in_scope === false && index >= 1 && index <= 4) {
    return 'skipped'
  }
  return 'completed'
}

function messageStages(item: ConversationMessage) {
  return item.scopeAssessment || item.processFailure ? answerStages : answerStages.slice(1)
}

function activeStageDetail(index: number) {
  if (index === answerStages.length - 1) return ''
  const step = index + 1
  const detail = activeStageDetails.value[step]
  if (detail) return detail
  if (answerProgress.value?.step === step) return answerProgress.value.label
  return ''
}

function historicalStageDetail(item: ConversationMessage, stage: string) {
  if (stage === '完成') return ''
  const step = answerStages.indexOf(stage) + 1
  if (item.processFailure?.failedStep === step) {
    return `${item.processFailure.label}失败：${item.processFailure.detail}`
  }
  const failureDetail = item.processFailure?.stageDetails[step]
  if (failureDetail) return failureDetail
  if (stage === '范围判断' && item.scopeAssessment) {
    return `方向相关性 ${percentage(item.scopeAssessment.relevance_score)}，${
      item.scopeAssessment.in_scope ? '进入后续流程' : '结束本次知识检索'
    }。${item.scopeAssessment.reason}`
  }
  if (stage === '语义理解' && item.queryAnalysis) {
    const intents = item.queryAnalysis.intents.length
      ? `；意图：${item.queryAnalysis.intents.join('、')}`
      : ''
    return `规范问题：${item.queryAnalysis.normalized_query}${intents}`
  }
  if (stage === '向量召回' && item.evaluation) {
    return `召回 ${item.evaluation.retrieved_count} 个候选知识点，其中 ${
      item.evaluation.relevant_count
    } 个达到相关性阈值。`
  }
  if (stage === 'Rerank重排' && item.evaluation) {
    const method = item.evaluation.rerank_applied ? 'Rerank' : '向量分数'
    return `${method}排序完成，最高相关性 ${percentage(
      item.evaluation.max_relevance_score,
    )}。`
  }
  if (stage === '生成回答' && item.model) return `使用 ${item.model} 完成回答生成。`
  return ''
}

function isProcessOpen(messageId: string) {
  return openProcessIds.value.has(messageId)
}

function setProcessOpen(messageId: string, open: boolean) {
  const nextIds = new Set(openProcessIds.value)
  if (open) nextIds.add(messageId)
  else nextIds.delete(messageId)
  openProcessIds.value = nextIds
}

function toggleProcess(messageId: string) {
  setProcessOpen(messageId, !isProcessOpen(messageId))
}

function activeStageDetailKey(index: number) {
  return `active:${index + 1}`
}

function historicalStageDetailKey(messageId: string, stage: string) {
  return `${messageId}:${answerStages.indexOf(stage) + 1}`
}

function isStageDetailOpen(key: string) {
  return !collapsedStageDetailKeys.value.has(key)
}

function toggleStageDetail(key: string) {
  const nextKeys = new Set(collapsedStageDetailKeys.value)
  if (nextKeys.has(key)) nextKeys.delete(key)
  else nextKeys.add(key)
  collapsedStageDetailKeys.value = nextKeys
}

function showCitation(citation: RagCitation) {
  selectedCitation.value = citation
  citationDrawerOpen.value = true
}

function percentage(value: number) {
  return `${Math.round(value * 100)}%`
}

onMounted(loadKnowledgeBases)
watch(() => route.query.new, newConversation)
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
            <div
              class="rag-history-heading"
              :aria-hidden="historyCollapsed"
              :inert="historyCollapsed"
            >
              <button
                type="button"
                class="rag-new-conversation rag-new-conversation-header"
                @click="newConversation"
              >
                新会话
              </button>
              <strong class="rag-history-title">历史对话</strong>
            </div>
            <a-tooltip :title="historyCollapsed ? '展开历史' : '收起历史'">
              <a-button
                type="text"
                class="rag-pane-toggle"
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
          <div
            class="rag-history-body"
            :aria-hidden="historyCollapsed"
            :inert="historyCollapsed"
          >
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
              :class="[
                `rag-message-${item.role}`,
                { 'rag-message-process': item.role === 'assistant' && (item.evaluation || item.processFailure) },
              ]"
            >
              <div class="rag-message-avatar">
                <UserOutlined v-if="item.role === 'user'" />
                <img
                  v-else
                  :src="assistantAvatar"
                  class="rag-message-avatar-image"
                  alt=""
                  aria-hidden="true"
                />
              </div>
              <div class="rag-message-content">
                <div
                  v-if="item.role === 'assistant' && (item.evaluation || item.processFailure)"
                  class="rag-process-summary"
                  :class="{ 'is-open': isProcessOpen(item.id) }"
                >
                  <button
                    type="button"
                    class="rag-process-summary-toggle"
                    :aria-expanded="isProcessOpen(item.id)"
                    @click="toggleProcess(item.id)"
                  >
                    <span class="rag-process-summary-title">
                      <CloseCircleOutlined v-if="item.processFailure" class="is-failed" />
                      <CheckOutlined v-else />
                      处理过程
                    </span>
                    <span v-if="item.processFailure">
                      失败 · 第 {{ item.processFailure.failedStep }}/{{ item.processFailure.total }} 步
                    </span>
                    <span v-else-if="item.scopeAssessment?.in_scope === false">
                      已结束 · 范围外
                    </span>
                    <span v-else>
                      已完成 · {{ messageStages(item).length }}/{{ messageStages(item).length }} · 100%
                    </span>
                    <CaretRightOutlined class="rag-process-summary-arrow" />
                  </button>
                  <div class="rag-process-summary-body">
                    <div class="rag-process-summary-content">
                      <div class="rag-answer-stages">
                        <div
                          v-for="(stage, index) in messageStages(item)"
                          :key="stage"
                          class="rag-answer-stage"
                          :class="`is-${historicalStageStatus(item, index)}`"
                        >
                          <span class="rag-answer-stage-icon">
                            <MinusOutlined v-if="historicalStageStatus(item, index) === 'skipped'" />
                            <CloseCircleOutlined
                              v-else-if="historicalStageStatus(item, index) === 'failed'"
                            />
                            <CheckOutlined
                              v-else-if="historicalStageStatus(item, index) === 'completed'"
                            />
                            <span v-else>{{ index + 1 }}</span>
                          </span>
                          <div class="rag-answer-stage-body">
                            <button
                              v-if="
                                historicalStageDetail(item, stage)
                                && !['pending', 'skipped'].includes(
                                  historicalStageStatus(item, index),
                                )
                              "
                              type="button"
                              class="rag-answer-stage-toggle"
                              :aria-expanded="isStageDetailOpen(
                                historicalStageDetailKey(item.id, stage),
                              )"
                              @click="toggleStageDetail(
                                historicalStageDetailKey(item.id, stage),
                              )"
                            >
                              <span>{{ stage }}</span>
                              <CaretRightOutlined
                                class="rag-answer-stage-arrow"
                                :class="{
                                  'is-open': isStageDetailOpen(
                                    historicalStageDetailKey(item.id, stage),
                                  ),
                                }"
                              />
                            </button>
                            <span v-else>{{ stage }}</span>
                            <div
                              v-if="
                                historicalStageDetail(item, stage)
                                && !['pending', 'skipped'].includes(
                                  historicalStageStatus(item, index),
                                )
                              "
                              class="rag-answer-stage-detail-body"
                              :class="{
                                'is-open': isStageDetailOpen(
                                  historicalStageDetailKey(item.id, stage),
                                ),
                              }"
                            >
                              <p class="rag-answer-stage-detail">
                                {{ historicalStageDetail(item, stage) }}
                              </p>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
                <div class="rag-message-bubble">{{ item.content }}</div>
                <div v-if="item.role === 'assistant' && item.evaluation" class="rag-message-meta">
                  <a-tag v-if="item.scopeAssessment?.in_scope === false" color="orange">
                    范围外 {{ percentage(item.scopeAssessment.relevance_score) }}
                  </a-tag>
                  <a-tag v-else :color="confidenceDisplay[item.evaluation.confidence].color">
                    相关性 {{ confidenceDisplay[item.evaluation.confidence].text }}
                    {{ percentage(item.evaluation.max_relevance_score) }}
                  </a-tag>
                  <span v-if="item.scopeAssessment?.in_scope !== false">
                    {{ item.evaluation.rerank_applied ? 'Rerank' : '向量排序' }}
                  </span>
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
              <div class="rag-message-avatar">
                <img
                  :src="assistantAvatar"
                  class="rag-message-avatar-image"
                  alt=""
                  aria-hidden="true"
                />
              </div>
              <div class="rag-message-content">
                <div class="rag-message-bubble rag-answering">
                  <div class="rag-answer-progress-header">
                    <strong>{{ answerProgress?.label ?? '正在处理问题' }}</strong>
                    <span>
                      第 {{ answerProgress?.step ?? 1 }}/{{ answerProgress?.total ?? answerStages.length }} 步
                      · {{ answerProgress?.percent ?? 0 }}%
                    </span>
                  </div>
                  <div class="rag-answer-progress-bar">
                    <span :style="{ width: `${answerProgress?.percent ?? 0}%` }" />
                  </div>
                  <div class="rag-answer-stages">
                    <div
                      v-for="(stage, index) in answerStages"
                      :key="stage"
                      class="rag-answer-stage"
                      :class="`is-${answerStageStatus(index)}`"
                    >
                      <span class="rag-answer-stage-icon">
                        <CheckOutlined v-if="answerStageStatus(index) === 'completed'" />
                        <LoadingOutlined v-else-if="answerStageStatus(index) === 'active'" />
                        <MinusOutlined v-else-if="answerStageStatus(index) === 'skipped'" />
                        <span v-else>{{ index + 1 }}</span>
                      </span>
                      <div class="rag-answer-stage-body">
                        <button
                          v-if="activeStageDetail(index)"
                          type="button"
                          class="rag-answer-stage-toggle"
                          :aria-expanded="isStageDetailOpen(activeStageDetailKey(index))"
                          @click="toggleStageDetail(activeStageDetailKey(index))"
                        >
                          <span>{{ stage }}</span>
                          <CaretRightOutlined
                            class="rag-answer-stage-arrow"
                            :class="{
                              'is-open': isStageDetailOpen(activeStageDetailKey(index)),
                            }"
                          />
                        </button>
                        <span v-else>{{ stage }}</span>
                        <div
                          v-if="activeStageDetail(index)"
                          class="rag-answer-stage-detail-body"
                          :class="{
                            'is-open': isStageDetailOpen(activeStageDetailKey(index)),
                          }"
                        >
                          <p class="rag-answer-stage-detail">{{ activeStageDetail(index) }}</p>
                        </div>
                        <div
                          v-if="index === 4 && streamingAnswer"
                          class="rag-streaming-answer"
                        >
                          {{ streamingAnswer }}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="rag-composer-shell">
            <div v-if="!messages.length && !answering" class="rag-composer-intro">
              <RobotOutlined />
              <strong>开始对话</strong>
            </div>
            <div
              v-if="!messages.length && !answering && (recommendationsLoading || recommendedQuestions.length)"
              class="rag-recommendations"
            >
              <div class="rag-recommendations-header">
                <strong>推荐问题</strong>
                <a-tooltip title="换一组推荐问题">
                  <a-button
                    type="text"
                    shape="circle"
                    :loading="recommendationsLoading"
                    aria-label="换一组推荐问题"
                    @click="loadRecommendations"
                  >
                    <template #icon><ReloadOutlined /></template>
                  </a-button>
                </a-tooltip>
              </div>
              <div class="rag-recommendation-grid">
                <button
                  v-for="item in recommendedQuestions"
                  :key="item.question"
                  type="button"
                  class="rag-recommendation-item"
                  @click="sendMessage(item.question)"
                >
                  {{ item.question }}
                </button>
              </div>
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
                    @click="sendMessage()"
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
            <div class="rag-evidence-title">
              <strong>引用来源</strong>
              <span>{{ activeCitations.length }} 条</span>
            </div>
            <a-tag
              v-if="activeEvaluation"
              :color="confidenceDisplay[activeEvaluation.confidence].color"
            >
              {{ percentage(activeEvaluation.max_relevance_score) }}
            </a-tag>
            <a-tooltip :title="evidenceCollapsed ? '展开引用' : '收起引用'">
              <a-button
                type="text"
                class="rag-pane-toggle"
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
          <div
            class="rag-evidence-content"
            :aria-hidden="evidenceCollapsed"
            :inert="evidenceCollapsed"
          >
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
          </div>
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
        <button type="button" class="rag-new-conversation" @click="newConversation">
          新会话
        </button>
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
