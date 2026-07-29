import axios from 'axios'

export const api = axios.create({
  baseURL: __API_V1_PREFIX__,
  timeout: __FRONTEND_API_TIMEOUT_MS__,
})
