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

export interface RagAnswerResponse {
  query: string
  provider: 'openai' | 'ollama'
  model: string
  answer: string
  citations: RagCitation[]
  evaluation: RagScoreSummary
}
