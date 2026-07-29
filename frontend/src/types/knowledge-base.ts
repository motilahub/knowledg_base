export interface KnowledgeBaseRecord {
  id: string
  name: string
  description: string | null
  document_count: number
  created_at: string
  updated_at: string
}
