<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'

type EventSummary = {
  id: string
  title: string
  location: string
  description: string | null
  starts_at: string
  ends_at: string
  slots_needed: number
  status: string
  created_at: string
  updated_at: string
}

type EventCreatePayload = {
  title: string
  type: string
  location: string
  date: string
  start_time: string
  end_time: string
  slots_needed: number
  notes: string
}

type EventCreateRequest = {
  title: string
  description: string | null
  location: string
  starts_at: string
  ends_at: string
  slots_needed: number
  status: 'draft'
}

const events = ref<EventSummary[]>([])
const isLoading = ref(false)
const isSubmitting = ref(false)
const isModalOpen = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

const form = reactive<EventCreatePayload>({
  title: 'Nuovo evento LILT',
  type: 'tour_prevenzione',
  location: 'Milano',
  date: '2026-07-20',
  start_time: '09:00',
  end_time: '13:00',
  slots_needed: 4,
  notes: '',
})

const statusLabelMap: Record<string, string> = {
  draft: 'Bozza',
  open: 'Aperto',
  closed: 'Chiuso',
  completed: 'Completato',
}

const typeLabelMap: Record<string, string> = {
  tour_prevenzione: 'Tour prevenzione',
  raccolta_fondi: 'Raccolta fondi',
  altro: 'Altro',
}

const sortedEvents = computed(() => events.value)
const router = useRouter()

const toEventDateTime = (date: string, time: string) => `${date}T${time}:00`

const getEventType = (event: EventSummary) => {
  const [type] = event.description?.split('\n', 1) ?? []
  return type && typeLabelMap[type] ? type : 'altro'
}

const getEventNotes = (event: EventSummary) => {
  const [, ...notes] = event.description?.split('\n') ?? []
  return notes.join('\n')
}

const formatDate = (value: string) =>
  new Date(value).toLocaleDateString('it-IT', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })

const formatTime = (value: string) =>
  new Date(value).toLocaleTimeString('it-IT', {
    hour: '2-digit',
    minute: '2-digit',
  })

const loadEvents = async () => {
  isLoading.value = true
  errorMessage.value = ''

  try {
    const response = await client.get<EventSummary[]>('/events')
    events.value = response.data
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Impossibile caricare gli eventi'
    } else {
      errorMessage.value = 'Impossibile caricare gli eventi'
    }
  } finally {
    isLoading.value = false
  }
}

const resetForm = () => {
  form.title = 'Nuovo evento LILT'
  form.type = 'tour_prevenzione'
  form.location = 'Milano'
  form.date = '2026-07-20'
  form.start_time = '09:00'
  form.end_time = '13:00'
  form.slots_needed = 4
  form.notes = ''
}

const openModal = () => {
  successMessage.value = ''
  errorMessage.value = ''
  isModalOpen.value = true
}

const closeModal = () => {
  isModalOpen.value = false
  resetForm()
}

const createEvent = async () => {
  isSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const response = await client.post<EventSummary>('/events', {
      title: form.title,
      description: [form.type, form.notes].filter(Boolean).join('\n') || null,
      location: form.location,
      starts_at: toEventDateTime(form.date, form.start_time),
      ends_at: toEventDateTime(form.date, form.end_time),
      slots_needed: form.slots_needed,
      status: 'draft',
    } satisfies EventCreateRequest)
    events.value = [response.data, ...events.value]
    successMessage.value = 'Evento creato con successo'
    closeModal()
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Impossibile creare l\'evento'
    } else {
      errorMessage.value = 'Impossibile creare l\'evento'
    }
  } finally {
    isSubmitting.value = false
  }
}

onMounted(() => {
  void loadEvents()
})
</script>

<template>
  <StaffShell title="Eventi" subtitle="Elenco eventi con creazione rapida in mock locale per costruire il flusso staff.">
    <div class="page-toolbar">
      <div>
        <strong>Catalogo eventi</strong>
        <p class="muted">Crea un nuovo evento LILT e vedilo comparire subito nella lista.</p>
      </div>
      <button class="primary-button" type="button" @click="openModal">Nuovo evento</button>
    </div>

    <p v-if="successMessage" class="pill page-feedback">{{ successMessage }}</p>
    <p v-if="errorMessage" class="error-text page-feedback">{{ errorMessage }}</p>

    <div v-if="isLoading" class="list-card empty-panel">
      <strong>Caricamento eventi...</strong>
      <p class="muted">Recupero dei dati mock dal backend locale.</p>
    </div>

    <div v-else class="hero-grid">
      <article v-for="event in sortedEvents" :key="event.id" class="list-card event-card clickable-card" @click="router.push(`/events/${event.id}`)">
        <div class="section-header">
          <strong>{{ event.title }}</strong>
          <span class="pill">{{ statusLabelMap[event.status] ?? event.status }}</span>
        </div>
        <p class="muted">{{ typeLabelMap[getEventType(event)] }} · {{ formatDate(event.starts_at) }}</p>
        <p>{{ event.location }} · {{ formatTime(event.starts_at) }} - {{ formatTime(event.ends_at) }}</p>
        <p>Posti richiesti: {{ event.slots_needed }}</p>
        <p v-if="getEventNotes(event)" class="muted">{{ getEventNotes(event) }}</p>
      </article>
    </div>

    <div v-if="isModalOpen" class="modal-backdrop" @click.self="closeModal">
      <section class="modal-sheet">
        <header class="modal-head">
          <div class="breadcrumb">
            <span>Eventi</span>
            <span class="sep">/</span>
            <span class="breadcrumb-active">Nuovo evento</span>
          </div>
          <button class="modal-close" type="button" aria-label="Chiudi" @click="closeModal">×</button>
        </header>

        <form class="event-form" @submit.prevent="createEvent">
          <input v-model="form.title" class="title-input" type="text" placeholder="Titolo evento" required />
          <textarea v-model="form.notes" class="desc-input" rows="1" placeholder="Aggiungi descrizione..." />

          <div class="modal-divider"></div>

          <div class="chip-row">
            <button
              type="button"
              class="type-chip"
              :class="{ active: form.type === 'tour_prevenzione' }"
              @click="form.type = 'tour_prevenzione'"
            >
              🧍 Tour prevenzione
            </button>
            <button
              type="button"
              class="type-chip"
              :class="{ active: form.type === 'raccolta_fondi' }"
              @click="form.type = 'raccolta_fondi'"
            >
              💰 Raccolta fondi
            </button>
            <button
              type="button"
              class="type-chip"
              :class="{ active: form.type === 'altro' }"
              @click="form.type = 'altro'"
            >
              📌 Altro
            </button>
          </div>

          <div class="meta-row">
            <label class="meta-field">
              <input v-model="form.date" type="date" required />
            </label>
            <label class="meta-field">
              <input v-model="form.start_time" type="time" required />
            </label>
            <label class="meta-field">
              <input v-model="form.end_time" type="time" required />
            </label>
            <label class="meta-field meta-field--grow">
              <input v-model="form.location" type="text" placeholder="Luogo" required />
            </label>
            <label class="meta-field meta-field--count">
              <input v-model.number="form.slots_needed" type="number" min="1" />
            </label>
          </div>

          <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>

          <footer class="modal-foot">
            <label class="template-check">
              <input type="checkbox" />
              Salva come modello
            </label>
            <div class="foot-actions">
              <button class="secondary-button" type="button" @click="closeModal">Annulla</button>
              <button class="primary-button" type="submit" :disabled="isSubmitting">
                {{ isSubmitting ? 'Creazione...' : 'Crea evento' }}
              </button>
            </div>
          </footer>
        </form>
      </section>
    </div>
  </StaffShell>
</template>
