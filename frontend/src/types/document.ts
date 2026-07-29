export interface DocumentRecord {
  id: string
  original_name: string
  content_type: string | null
  file_size: number
  sha256: string
  status: 'uploaded'
  created_at: string
}

