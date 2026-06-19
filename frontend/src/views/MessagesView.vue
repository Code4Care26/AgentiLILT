<script setup lang="ts">
import axios from 'axios'
import { onMounted, reactive, ref } from 'vue'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'

type TestMessageRecord = {
  id: string
  phone: string
  message: string
  recipient_name: string
  status: string
  sent_at: string
}

type TestMessageListResponse = {
  items: TestMessageRecord[]
}

const form = reactive({
  phone: '+393331112233',
  recipient_name: 'Giulia Rinaldi',
  message: 'Ciao! Questo e un messaggio WhatsApp di prova inviato dalla dashboard staff LILT.',
})

const isSubmitting = ref(false)
const isLoading = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const messages = ref<TestMessageRecord[]>([])

const loadMessages = async () => {
  isLoading.value = true

  try {
    const response = await client.get<TestMessageListResponse>('/messages/test-send')
    messages.value = response.data.items
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Impossibile caricare gli invii recenti'
    } else {
      errorMessage.value = 'Impossibile caricare gli invii recenti'
    }
  } finally {
    isLoading.value = false
  }
}

const submit = async () => {
  isSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const response = await client.post<TestMessageRecord>('/messages/test-send', form)
    messages.value = [response.data, ...messages.value]
    successMessage.value = 'Messaggio inviato con successo'
    form.message = 'Ciao! Questo e un messaggio WhatsApp di prova inviato dalla dashboard staff LILT.'
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? "Errore nell'invio del messaggio"
    } else {
      errorMessage.value = "Errore nell'invio del messaggio"
    }
  } finally {
    isSubmitting.value = false
  }
}

onMounted(() => {
  void loadMessages()
})
</script>

<template>
  <StaffShell
    title="Prova Messaggi WhatsApp"
    subtitle="Testa l'invio di un messaggio personalizzato verso un numero volontario in mock locale."
  >
    <div class="two-column">
      <section class="list-card">
        <div class="section-header">
          <strong>Invio personalizzato</strong>
          <span class="pill">Mock API</span>
        </div>

        <form class="auth-form" @submit.prevent="submit">
          <label class="field">
            <span>Numero di telefono</span>
            <input v-model="form.phone" type="text" placeholder="+393331112233" required />
          </label>

          <label class="field">
            <span>Nome destinatario</span>
            <input v-model="form.recipient_name" type="text" placeholder="Giulia Rinaldi" />
          </label>

          <label class="field">
            <span>Testo del messaggio</span>
            <textarea v-model="form.message" placeholder="Scrivi il testo del messaggio" required />
          </label>

          <p class="muted">Usa questo pannello per simulare messaggi liberi prima dell'integrazione reale con WhatsApp.</p>
          <p v-if="successMessage" class="pill">{{ successMessage }}</p>
          <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>

          <button class="primary-button" type="submit" :disabled="isSubmitting">
            {{ isSubmitting ? 'Invio in corso...' : 'Invia messaggio test' }}
          </button>
        </form>
      </section>

      <section class="list-card">
        <div class="section-header">
          <strong>Invii recenti</strong>
          <span class="muted">{{ isLoading ? 'Aggiornamento...' : `${messages.length} record` }}</span>
        </div>

        <ul class="list">
          <li v-for="message in messages" :key="message.id">
            <div>
              <strong>{{ message.recipient_name }}</strong>
              <p class="muted">{{ message.phone }}</p>
              <p>{{ message.message }}</p>
            </div>
            <div>
              <span class="pill">{{ message.status }}</span>
              <p class="muted">{{ new Date(message.sent_at).toLocaleString('it-IT') }}</p>
            </div>
          </li>
        </ul>
      </section>
    </div>
  </StaffShell>
</template>