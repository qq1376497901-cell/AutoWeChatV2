import { createRouter, createWebHistory, RouteRecordRaw } from 'vue-router'

const routes: Array<RouteRecordRaw> = [
  {
    path: '/',
    redirect: '/conversations'
  },
  {
    path: '/conversations',
    name: 'Conversations',
    component: () => import('@/views/ConversationsView.vue')
  },
  {
    path: '/conversations/:id',
    name: 'ChatDetail',
    component: () => import('@/views/ChatDetailView.vue')
  },
  {
    path: '/contacts',
    name: 'Contacts',
    component: () => import('@/views/ContactsView.vue')
  },
  {
    path: '/contacts/:id',
    name: 'ContactDetail',
    component: () => import('@/views/ContactDetailView.vue')
  },
  {
    path: '/chatrooms',
    name: 'Chatrooms',
    component: () => import('@/views/ChatroomsView.vue')
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('@/views/SettingsView.vue'),
    redirect: '/settings/ai',
    children: [
      {
        path: 'ai',
        name: 'SettingsAI',
        component: () => import('@/views/settings/AISettings.vue')
      },
      {
        path: 'wechat',
        name: 'SettingsWechat',
        component: () => import('@/views/settings/WechatSettings.vue')
      },
      {
        path: 'sync',
        name: 'SettingsSync',
        component: () => import('@/views/settings/SyncSettings.vue')
      }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
