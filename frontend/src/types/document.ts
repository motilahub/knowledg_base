export interface DocumentRecord {
  id: string
  knowledge_base_id: string
  original_name: string
  content_type: string | null
  file_size: number
  sha256: string
  status: 'uploaded' | 'extracting' | 'extracted' | 'processing' | 'indexing' | 'ready' | 'failed'
  total_page_count: number
  ocr_page_count: number
  chunk_count: number
  error_message: string | null
  processed_at: string | null
  created_at: string
}

export interface DocumentChunkRecord {
  id: string
  document_id: string
  chunk_index: number
  page_number: number
  content: string
  content_hash: string
  created_at: string
}

export interface DocumentPageRecord {
  id: string
  document_id: string
  page_number: number
  source_type: 'native' | 'ocr'
  original_content: string
  content: string
  created_at: string
  updated_at: string
}

export interface DocumentContentRecord {
  document_id: string
  original_name: string
  status: DocumentRecord['status']
  pages: DocumentPageRecord[]
}

export interface DocumentListResponse {
  items: DocumentRecord[]
  pagination: {
    page: number
    page_size: number
    total: number
  }
}
