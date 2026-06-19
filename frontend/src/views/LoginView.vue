<script setup lang="ts">
import axios from 'axios'
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'

const authStore = useAuthStore()
const router = useRouter()
const isSubmitting = ref(false)
const errorMessage = ref('')

const form = reactive({
  usernameOrEmail: 'staff@lilt.it',
  password: 'demo',
})

const submit = async () => {
  isSubmitting.value = true
  errorMessage.value = ''

  try {
    await authStore.login({
      email: form.usernameOrEmail,
      password: form.password,
    })
    await router.push('/events')
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Impossibile effettuare il login'
    } else {
      errorMessage.value = 'Impossibile effettuare il login'
    }
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <section class="auth-card">
      <header class="auth-header">
        <div>
          <div class="brand-mark" aria-hidden="true"></div>
          <h1>LILT Volontari</h1>
          <p class="muted">Accesso staff per eventi, candidature e report ore.</p>
        </div>
      </header>

      <form class="auth-form" @submit.prevent="submit">
        <label class="field">
          <span>Username o Email</span>
          <input v-model="form.usernameOrEmail" type="text" autocomplete="username" required />
        </label>

        <label class="field">
          <span>Password</span>
          <input v-model="form.password" type="password" autocomplete="current-password" required />
        </label>

        <p class="muted">Credenziali demo: staff@lilt.it / demo</p>
        <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>

        <button class="primary-button" type="submit" :disabled="isSubmitting">
          {{ isSubmitting ? 'Accesso in corso...' : 'Accedi' }}
        </button>
      </form>
    </section>
  </div>
</template>
