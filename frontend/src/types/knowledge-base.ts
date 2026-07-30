export interface KnowledgeBaseRecord {
  id: string
  name: string
  description: string | null
  document_count: number
  created_at: string
  updated_at: string
}

export interface KnowledgeBaseListResponse {
  items: KnowledgeBaseRecord[]
  pagination: {
    page: number
    page_size: number
    total: number
  }
}
