import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'status',
      component: () => import('../views/StatusView.vue'),
      meta: { title: '系统状态', workspace: true },
    },
    {
      path: '/documents',
      name: 'documents',
      component: () => import('../views/DocumentsView.vue'),
      meta: { title: '文档管理', workspace: true },
    },
    {
      path: '/knowledge-bases',
      name: 'knowledge-bases',
      component: () => import('../views/KnowledgeBasesView.vue'),
      meta: { title: '知识库管理', workspace: true },
    },
    {
      path: '/chat',
      name: 'chat',
      component: () => import('../views/ChatView.vue'),
      meta: { title: 'AI 知识库问答', workspace: true },
    },
  ],
})

export default router
