<script setup lang="ts">
import axios from 'axios'
import { onMounted, reactive, ref } from 'vue'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'

type Volunteer = {
  id: string
  full_name: string
  phone_e164: string
  email: string | null
  whatsapp_opt_in: boolean
}

const volunteers = ref<Volunteer[]>([])
const isLoading = ref(false)
const errorMessage = ref('')
const isAddContactFormVisible = ref(false)

const contactForm = reactive({
  full_name: '',
  phone: '',
  email: '',
  whatsapp_opt_in: true,
})

const toggleAddContactForm = () => {
  isAddContactFormVisible.value = !isAddContactFormVisible.value
}

const loadVolunteers = async () => {
  isLoading.value = true
  errorMessage.value = ''

  try {
    const response = await client.get<Volunteer[]>('/volunteers')
    volunteers.value = response.data
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Impossibile caricare i volontari'
    } else {
      errorMessage.value = 'Impossibile caricare i volontari'
    }
  } finally {
    isLoading.value = false
  }
}

onMounted(() => {
  void loadVolunteers()
})
</script>

<template>
  <StaffShell title="Volontari" subtitle="Directory iniziale con spazio per import CSV, ricerca e gestione candidatura.">
    <div class="two-column">
      <section class="list-card">
        <div class="section-header">
          <strong>Elenco contatti</strong>
          <div class="header-actions">
            <span class="muted">{{ isLoading ? 'Caricamento...' : `${volunteers.length} contatti` }}</span>
            <button class="secondary-button" type="button" @click="toggleAddContactForm">
              aggiungi contatto
            </button>
          </div>
        </div>

        <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>

        <form v-if="isAddContactFormVisible" class="auth-form">
          <label class="field">
            <span>Full name</span>
            <input v-model="contactForm.full_name" type="text" placeholder="Nome e cognome" />
          </label>

          <label class="field">
            <span>Phone</span>
            <input v-model="contactForm.phone" type="text" placeholder="Numero WhatsApp" />
          </label>

          <label class="field">
            <span>Email</span>
            <input v-model="contactForm.email" type="text" placeholder="email@example.com" />
          </label>

          <label class="switch-field">
            <span>WhatsApp opt in</span>
            <input v-model="contactForm.whatsapp_opt_in" type="checkbox" />
            <span class="switch-track" aria-hidden="true">
              <span class="switch-thumb"></span>
            </span>
          </label>
        </form>

        <ul class="list">
          <li v-for="volunteer in volunteers" :key="volunteer.id">
            <div>
              <strong>{{ volunteer.full_name }}</strong>
              <p class="muted">{{ volunteer.phone_e164 }}</p>
            </div>
            <span>{{ volunteer.whatsapp_opt_in ? 'WhatsApp attivo' : 'WhatsApp non attivo' }}</span>
          </li>
        </ul>
      </section>

      <section class="list-card">
        <strong>Prossimo step</strong>
        <p class="muted">Aggiungere import CSV, ricerca e modal di creazione.</p>
      </section>
    </div>
  </StaffShell>
</template>
