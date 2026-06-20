import { createRouter, createWebHistory } from 'vue-router'

import LoginView from '../views/LoginView.vue'
import MessagesView from '../views/MessagesView.vue'
import EventsView from '../views/EventsView.vue'
import EventDetailView from '../views/EventDetailView.vue'
import VolunteersView from '../views/VolunteersView.vue'
import ProgramView from '../views/ProgramView.vue'
import ReportsView from '../views/ReportsView.vue'
import ReplyView from '../views/ReplyView.vue'
import NotFoundView from '../views/NotFoundView.vue'
import AdminView from '../views/AdminView.vue'
import { pinia } from '../stores'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
    history: createWebHistory(),
    routes: [
        {
            path: '/',
            redirect: '/events',
        },
        {
            path: '/login',
            component: LoginView,
        },
        {
            path: '/events',
            component: EventsView,
            meta: { requiresAuth: true },
        },
        {
            path: '/events/:id',
            component: EventDetailView,
            meta: { requiresAuth: true },
        },
        {
            path: '/volunteers',
            component: VolunteersView,
            meta: { requiresAuth: true },
        },
        {
            path: '/program',
            component: ProgramView,
            meta: { requiresAuth: true },
        },
        {
            path: '/reports',
            component: ReportsView,
            meta: { requiresAuth: true },
        },
        {
            path: '/messages',
            component: MessagesView,
            meta: { requiresAuth: true },
        },
        {
            path: '/admin',
            component: AdminView,
            meta: { requiresAuth: true },
        },
        {
            path: '/r/:token',
            component: ReplyView,
        },
        {
            path: '/:pathMatch(.*)*',
            component: NotFoundView,
        },
    ],
})

router.beforeEach((to) => {
    const authStore = useAuthStore(pinia)
    authStore.hydrate()

    if (to.meta.requiresAuth && !authStore.isAuthenticated) {
        return '/login'
    }

    if (to.path === '/login' && authStore.isAuthenticated) {
        return '/events'
    }

    return true
})

export default router
