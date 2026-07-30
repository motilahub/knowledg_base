export interface RagCitation {
  rank: number
  chunk_id: string
  document_id: string
  original_name: string
  page_number: number
  chunk_index: number
  content: string
  vector_score: number
  rerank_score: number | null
  relevance_score: number
}

export interface RagScoreSummary {
  retrieved_count: number
  relevant_count: number
  max_relevance_score: number
  average_relevance_score: number
  confidence: 'high' | 'medium' | 'low' | 'none'
  rerank_applied: boolean
}

export interface RagQueryAnalysis {
  original_query: string
  normalized_query: string
  intents: string[]
  entities: Record<string, string>
  sub_queries: string[]
  needs_clarification: boolean
  clarification_question: string | null
  confidence: number
  fallback_used: boolean
}

export interface RagScopeAssessment {
  knowledge_base_name: string
  relevance_score: number
  in_scope: boolean
  reason: string
}

export interface RagAnswerResponse {
  query: string
  provider: 'openai' | 'ollama'
  model: string
  answer: string
  citations: RagCitation[]
  evaluation: RagScoreSummary
  query_analysis: RagQueryAnalysis | null
  scope_assessment: RagScopeAssessment | null
}

export interface RagConversationSummary {
  id: string
  knowledge_base_id: string
  knowledge_base_name: string
  title: string
  message_count: number
  created_at: string
  updated_at: string
}

export interface RagConversationMessage {
  id: string
  sequence: number
  role: 'user' | 'assistant'
  content: string
  citations: RagCitation[]
  evaluation: RagScoreSummary | null
  provider: 'openai' | 'ollama' | null
  model: string | null
  query_analysis: RagQueryAnalysis | null
  scope_assessment: RagScopeAssessment | null
  created_at: string
}

export interface RagConversationDetail extends RagConversationSummary {
  messages: RagConversationMessage[]
}

export interface RagRecommendedQuestion {
  question: string
  max_relevance_score: number
}

export interface RagAnswerProgress {
  step: number
  total: number
  label: string
  status: 'active' | 'completed'
  percent: number
}

export interface RagStageDetail {
  step: number
  detail: string
}

export interface RagConversationAnswerResponse extends RagAnswerResponse {
  conversation_id: string
  conversation_title: string
  user_message_id: string
  assistant_message_id: string
}
