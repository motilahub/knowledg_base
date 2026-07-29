export interface ComponentStatus {
  status: string
  detail?: string
  provider?: string
  model?: string
  language?: string
  collection?: string
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  components: Record<string, ComponentStatus>
}

