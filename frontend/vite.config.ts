import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

const projectRoot = fileURLToPath(new URL('..', import.meta.url))

function requiredValue(env: Record<string, string>, key: string) {
  const value = env[key]
  if (!value) throw new Error(`缺少环境变量：${key}`)
  return value
}

function positiveInteger(env: Record<string, string>, key: string) {
  const value = Number(requiredValue(env, key))
  if (!Number.isInteger(value) || value <= 0) {
    throw new Error(`${key} 必须是正整数`)
  }
  return value
}

function booleanValue(env: Record<string, string>, key: string) {
  const value = requiredValue(env, key).toLowerCase()
  if (!['true', 'false'].includes(value)) {
    throw new Error(`${key} 必须是 true 或 false`)
  }
  return value === 'true'
}

function positiveIntegerList(env: Record<string, string>, key: string) {
  const values = requiredValue(env, key).split(',').map(value => Number(value.trim()))
  if (!values.length || values.some(value => !Number.isInteger(value) || value <= 0)) {
    throw new Error(`${key} 必须是逗号分隔的正整数`)
  }
  return values
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, projectRoot, '')
  const proxyPath = requiredValue(env, 'FRONTEND_API_PROXY_PATH')

  return {
    envDir: projectRoot,
    plugins: [vue()],
    define: {
      __API_V1_PREFIX__: JSON.stringify(requiredValue(env, 'API_V1_PREFIX')),
      __APP_ENV__: JSON.stringify(requiredValue(env, 'APP_ENV')),
      __APP_VERSION__: JSON.stringify(requiredValue(env, 'APP_VERSION')),
      __VITE_APP_TITLE__: JSON.stringify(requiredValue(env, 'VITE_APP_TITLE')),
      __VITE_APP_DESCRIPTION__: JSON.stringify(requiredValue(env, 'VITE_APP_DESCRIPTION')),
      __FRONTEND_API_TIMEOUT_MS__: JSON.stringify(
        positiveInteger(env, 'FRONTEND_API_TIMEOUT_MS'),
      ),
      __FRONTEND_DOCUMENT_PROCESS_TIMEOUT_MS__: JSON.stringify(
        positiveInteger(env, 'FRONTEND_DOCUMENT_PROCESS_TIMEOUT_MS'),
      ),
      __FRONTEND_RAG_TIMEOUT_MS__: JSON.stringify(
        positiveInteger(env, 'FRONTEND_RAG_TIMEOUT_MS'),
      ),
      __FRONTEND_RAG_PROCESS_AUTO_COLLAPSE_DELAY_MS__: JSON.stringify(
        positiveInteger(env, 'FRONTEND_RAG_PROCESS_AUTO_COLLAPSE_DELAY_MS'),
      ),
      __APP_TIMEZONE__: JSON.stringify(requiredValue(env, 'APP_TIMEZONE')),
      __ALLOWED_DOCUMENT_EXTENSIONS__: JSON.stringify(
        requiredValue(env, 'ALLOWED_DOCUMENT_EXTENSIONS'),
      ),
      __MAX_UPLOAD_SIZE_MB__: JSON.stringify(positiveInteger(env, 'MAX_UPLOAD_SIZE_MB')),
      __DOCUMENT_LIST_DEFAULT_PAGE_SIZE__: JSON.stringify(
        positiveInteger(env, 'DOCUMENT_LIST_DEFAULT_LIMIT'),
      ),
      __DOCUMENT_LIST_PAGE_SIZE_OPTIONS__: JSON.stringify(
        positiveIntegerList(env, 'DOCUMENT_LIST_PAGE_SIZE_OPTIONS'),
      ),
      __KNOWLEDGE_BASE_LIST_DEFAULT_PAGE_SIZE__: JSON.stringify(
        positiveInteger(env, 'KNOWLEDGE_BASE_LIST_DEFAULT_LIMIT'),
      ),
      __KNOWLEDGE_BASE_LIST_PAGE_SIZE_OPTIONS__: JSON.stringify(
        positiveIntegerList(env, 'KNOWLEDGE_BASE_LIST_PAGE_SIZE_OPTIONS'),
      ),
      __RAG_HISTORY_MAX_MESSAGES__: JSON.stringify(
        positiveInteger(env, 'RAG_HISTORY_MAX_MESSAGES'),
      ),
    },
    server: {
      host: requiredValue(env, 'FRONTEND_HOST'),
      port: positiveInteger(env, 'FRONTEND_PORT'),
      strictPort: booleanValue(env, 'FRONTEND_STRICT_PORT'),
      proxy: {
        [proxyPath]: {
          target: requiredValue(env, 'FRONTEND_API_PROXY_TARGET'),
          changeOrigin: booleanValue(env, 'FRONTEND_API_PROXY_CHANGE_ORIGIN'),
        },
      },
    },
  }
})
