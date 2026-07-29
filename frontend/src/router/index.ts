import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'status',
      component: () => import('../views/StatusView.vue'),
    },
    {
      path: '/documents',
      name: 'documents',
      component: () => import('../views/DocumentsView.vue'),
    },
    {
      path: '/knowledge-bases',
      name: 'knowledge-bases',
      component: () => import('../views/KnowledgeBasesView.vue'),
    },
  ],
})

export default router
