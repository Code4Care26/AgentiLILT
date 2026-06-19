<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'

defineProps<{ title: string; subtitle: string }>()

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const currentPath = computed(() => route.fullPath)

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
        <strong>LILT Volontari</strong>
        <small>Bootstrap operativo per hackathon</small>
      </div>

      <nav class="nav-links">
        <RouterLink class="nav-link" to="/events">Eventi</RouterLink>
        <RouterLink class="nav-link" to="/volunteers">Volontari</RouterLink>
        <RouterLink class="nav-link" to="/reports">Report ore</RouterLink>
        <RouterLink class="nav-link" to="/messages">Test WhatsApp</RouterLink>
      </nav>

      <div>
        <small>Route attuale</small>
        <div class="route-chip">{{ currentPath }}</div>
      </div>

      <button class="ghost-button" type="button" @click="logout">Logout</button>
    </aside>

    <main class="content-shell">
      <section class="page-card">
        <header class="page-header">
          <div>
            <h1>{{ title }}</h1>
            <p class="muted">{{ subtitle }}</p>
          </div>
          <span class="pill">Scaffold attivo</span>
        </header>

        <slot />
      </section>
    </main>
  </div>
</template>
