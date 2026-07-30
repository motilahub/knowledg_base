import type {
  RagAnswerProgress,
  RagConversationAnswerResponse,
  RagQueryAnalysis,
  RagScopeAssessment,
  RagStageDetail,
} from '../types/rag'

interface StreamHandlers {
  onProgress: (progress: RagAnswerProgress) => void
  onQueryAnalysis: (analysis: RagQueryAnalysis) => void
  onScopeAssessment: (assessment: RagScopeAssessment) => void
  onStageDetail: (detail: RagStageDetail) => void
  onDelta: (content: string) => void
}

export async function streamConversationAnswer(
  conversationId: string,
  query: string,
  handlers: StreamHandlers,
): Promise<RagConversationAnswerResponse> {
  const controller = new AbortController()
  const timeout = window.setTimeout(
    () => controller.abort(),
    __FRONTEND_RAG_TIMEOUT_MS__,
  )
  try {
    const response = await fetch(
      `${__API_V1_PREFIX__}/rag/conversations/${conversationId}/answer/stream`,
      {
        method: 'POST',
        headers: {
          Accept: 'text/event-stream',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ query }),
        signal: controller.signal,
      },
    )
    if (!response.ok) {
      const payload = await response.json().catch(() => undefined)
      throw new Error(payload?.detail ?? `请求失败：HTTP ${response.status}`)
    }
    if (!response.body) throw new Error('浏览器未收到流式响应。')

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let result: RagConversationAnswerResponse | undefined

    while (true) {
      const { done, value } = await reader.read()
      buffer += decoder.decode(value, { stream: !done })
      const blocks = buffer.split('\n\n')
      buffer = blocks.pop() ?? ''
      for (const block of blocks) {
        const event = parseEvent(block)
        if (!event) continue
        if (event.type === 'progress') {
          handlers.onProgress(event.data as unknown as RagAnswerProgress)
        } else if (event.type === 'scope_assessment') {
          handlers.onScopeAssessment(event.data as unknown as RagScopeAssessment)
        } else if (event.type === 'stage_detail') {
          handlers.onStageDetail(event.data as unknown as RagStageDetail)
        } else if (event.type === 'query_analysis') {
          handlers.onQueryAnalysis(event.data as unknown as RagQueryAnalysis)
        } else if (event.type === 'delta') {
          handlers.onDelta(String(event.data.content ?? ''))
        } else if (event.type === 'result') {
          result = event.data as unknown as RagConversationAnswerResponse
        } else if (event.type === 'error') {
          throw new Error(String(event.data.detail ?? '知识库问答失败。'))
        }
      }
      if (done) break
    }

    if (!result) throw new Error('流式回答未返回最终结果。')
    return result
  } finally {
    window.clearTimeout(timeout)
  }
}

function parseEvent(block: string) {
  let type = 'message'
  const dataLines: string[] = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) type = line.slice(6).trim()
    if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
  }
  if (!dataLines.length) return undefined
  return {
    type,
    data: JSON.parse(dataLines.join('\n')) as Record<string, unknown>,
  }
}
