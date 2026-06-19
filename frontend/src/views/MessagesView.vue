<script setup lang="ts">
import axios from 'axios'
import { reactive, ref } from 'vue'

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

type WhatsAppMessageResponse = {
  received: boolean
  message: string
  meta_request: {
    payload: {
      to: string
    }
  }
}

const form = reactive({
  phone: '+393331112233',
  recipient_name: 'Giulia Rinaldi',
  message: 'Ciao! Questo e un messaggio WhatsApp di prova inviato dalla dashboard staff LILT.',
})

const isSubmitting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const messages = ref<TestMessageRecord[]>([])

const submit = async () => {
  isSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const response = await client.post<WhatsAppMessageResponse>('/whatsapp/message', {
      to: form.phone,
      message: form.message,
    })
    messages.value = [{
      id: `msg-${Date.now()}`,
      phone: response.data.meta_request.payload.to,
      recipient_name: form.recipient_name || 'Destinatario test',
      message: response.data.message,
      status: response.data.received ? 'received' : 'failed',
      sent_at: new Date().toISOString(),
    }, ...messages.value]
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
          <span class="muted">{{ `${messages.length} record` }}</span>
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