<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'

defineProps<{ title: string; subtitle: string; hideIntro?: boolean }>()

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const currentPath = computed(() => route.fullPath)

const navItems = [
  { to: '/events', label: 'Eventi', icon: 'calendar' },
  { to: '/volunteers', label: 'Volontari', icon: 'users' },
  { to: '/program', label: 'Programma', icon: 'program' },
  { to: '/reports', label: 'Report ore', icon: 'chart' },
  { to: '/messages', label: 'Comunicazioni', icon: 'message' },
]

const adminItem = { to: '/admin', label: 'Admin' }

const logout = () => {
  authStore.logout()
  void router.push('/login')
}
</script>

<template>
  <div class="staff-shell page-shell">
    <aside class="sidebar">
      <div class="brand">
        <img src="/logo.png" alt="LILT" class="brand-logo" aria-hidden="true" />
        <div class="brand-text">
          <strong>LILT Volontari</strong>
          <small>Bootstrap operativo</small>
        </div>
      </div>

      <div class="nav-group">
        <span class="nav-group-label">Workspace</span>
        <nav class="nav-links">
          <RouterLink v-for="item in navItems" :key="item.to" class="nav-link" :to="item.to">
            <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
              stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <template v-if="item.icon === 'calendar'">
                <rect x="3" y="4" width="18" height="18" rx="2" />
                <path d="M16 2v4M8 2v4M3 10h18" />
              </template>
              <template v-else-if="item.icon === 'users'">
                <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
                <circle cx="9" cy="7" r="4" />
                <path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" />
              </template>
              <template v-else-if="item.icon === 'chart'">
                <path d="M3 3v18h18" />
                <path d="M7 15l3-4 3 2 4-6" />
              </template>
              <template v-else-if="item.icon === 'program'">
                <rect x="3" y="5" width="18" height="16" rx="2" />
                <path d="M8 3v4M16 3v4M3 11h18M8 15h2M14 15h2" />
              </template>
              <template v-else>
                <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
              </template>
            </svg>
            <span>{{ item.label }}</span>
          </RouterLink>
        </nav>
      </div>

      <div class="nav-group">
        <span class="nav-group-label">Admin</span>
        <nav class="nav-links">
          <RouterLink class="nav-link" :to="adminItem.to">
            <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
              stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
              <path d="M9 12l2 2 4-5" />
            </svg>
            <span>{{ adminItem.label }}</span>
          </RouterLink>
        </nav>
      </div>

      <div class="sidebar-spacer" />

      <div class="nav-group">
        <span class="nav-group-label">Sessione</span>
        <div class="route-chip">{{ currentPath }}</div>
      </div>

      <button class="ghost-button sidebar-logout" type="button" @click="logout">
        <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" />
        </svg>
        <span>Logout</span>
      </button>
    </aside>

    <main class="content-shell">
      <header class="topbar">
        <div class="topbar-crumbs">
          <span class="crumb-muted">LILT</span>
          <span class="crumb-sep">/</span>
          <span class="crumb-active">{{ title }}</span>
        </div>
      </header>

      <section class="content-body">
        <div v-if="!hideIntro" class="page-intro">
          <h1>{{ title }}</h1>
          <p class="muted">{{ subtitle }}</p>
        </div>

        <slot />
      </section>
    </main>
  </div>
</template>
