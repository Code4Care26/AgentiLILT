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
  duration_hours: number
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

type EventSortKey =
  | 'title'
  | 'type'
  | 'starts_at'
  | 'duration_hours'
  | 'location'
  | 'slots_needed'
  | 'status'

type SortDirection = 'asc' | 'desc'

const events = ref<EventSummary[]>([])
const isLoading = ref(false)
const isSubmitting = ref(false)
const deletingEventId = ref<string | null>(null)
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

const router = useRouter()

const statusFilter = ref<'all' | 'draft' | 'open' | 'closed' | 'completed'>('all')
const typeFilter = ref<'all' | 'tour_prevenzione' | 'raccolta_fondi' | 'altro'>('all')
const searchQuery = ref('')
const sortKey = ref<EventSortKey>('starts_at')
const sortDirection = ref<SortDirection>('desc')

const toEventDateTime = (date: string, time: string) => `${date}T${time}:00`

const getEventType = (event: EventSummary) => {
  const [type] = event.description?.split('\n', 1) ?? []
  return type && typeLabelMap[type] ? type : 'altro'
}

const getEventNotes = (event: EventSummary) => {
  const [, ...notes] = event.description?.split('\n') ?? []
  return notes.join('\n')
}

const statusTabs = computed(() => {
  const base = [
    { key: 'all' as const, label: 'Tutti' },
    { key: 'open' as const, label: 'Aperto' },
    { key: 'draft' as const, label: 'Bozza' },
    { key: 'closed' as const, label: 'Chiuso' },
    { key: 'completed' as const, label: 'Completato' },
  ]
  return base.map((tab) => ({
    ...tab,
    count:
      tab.key === 'all'
        ? events.value.length
        : events.value.filter((e) => e.status === tab.key).length,
  }))
})

const filteredEvents = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return events.value.filter((event) => {
    if (statusFilter.value !== 'all' && event.status !== statusFilter.value) return false
    if (typeFilter.value !== 'all' && getEventType(event) !== typeFilter.value) return false
    if (q) {
      const haystack = `${event.title} ${event.location} ${getEventNotes(event)}`.toLowerCase()
      if (!haystack.includes(q)) return false
    }
    return true
  })
})

const sortedFilteredEvents = computed(() => {
  const direction = sortDirection.value === 'asc' ? 1 : -1
  const getSortableValue = (event: EventSummary): string | number => {
    if (sortKey.value === 'type') return typeLabelMap[getEventType(event)] ?? ''
    return event[sortKey.value]
  }

  return [...filteredEvents.value].sort((a, b) => {
    const aValue = getSortableValue(a)
    const bValue = getSortableValue(b)

    if (sortKey.value === 'starts_at') {
      return (new Date(String(aValue)).getTime() - new Date(String(bValue)).getTime()) * direction
    }

    if (typeof aValue === 'number' && typeof bValue === 'number') {
      return (aValue - bValue) * direction
    }

    return String(aValue).localeCompare(String(bValue), 'it-IT', { sensitivity: 'base' }) * direction
  })
})

const toggleSort = (key: EventSortKey) => {
  if (sortKey.value === key) {
    sortDirection.value = sortDirection.value === 'asc' ? 'desc' : 'asc'
    return
  }
  sortKey.value = key
  sortDirection.value = key === 'starts_at' ? 'desc' : 'asc'
}

const sortIndicator = (key: EventSortKey) => {
  if (sortKey.value !== key) return ''
  return sortDirection.value === 'asc' ? '▲' : '▼'
}

const hasActiveFilters = computed(
  () => statusFilter.value !== 'all' || typeFilter.value !== 'all' || searchQuery.value.trim() !== '',
)

const clearFilters = () => {
  statusFilter.value = 'all'
  typeFilter.value = 'all'
  searchQuery.value = ''
}

const formatDate = (value: string) =>
  new Date(value).toLocaleDateString('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })

const formatTime = (value: string) =>
  new Date(value).toLocaleTimeString('it-IT', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

const formatDuration = (hours: number) => {
  const value = Number.isInteger(hours)
    ? String(hours)
    : hours.toLocaleString('it-IT', { maximumFractionDigits: 2 })
  return `${value} h`
}

const formatPreviewDate = (value: string) => {
  if (!value) return 'GG/MM/AAAA'
  const [year, month, day] = value.split('-')
  if (!year || !month || !day) return 'GG/MM/AAAA'
  return `${day}/${month}/${year}`
}

const formatPreviewTimeParts = (value: string) => {
  const [hours = '--', minutes = '--'] = value.split(':')
  return {
    hours: hours.padStart(2, '0'),
    minutes: minutes.padStart(2, '0'),
    label: value || '--:--',
  }
}

const previewDate = computed(() => formatPreviewDate(form.date))
const startClock = computed(() => formatPreviewTimeParts(form.start_time))
const endClock = computed(() => formatPreviewTimeParts(form.end_time))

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

const deleteDraftEvent = async (event: EventSummary) => {
  if (event.status !== 'draft' || deletingEventId.value) return
  const confirmed = window.confirm(`Eliminare l'evento "${event.title}"?`)
  if (!confirmed) return

  deletingEventId.value = event.id
  errorMessage.value = ''
  successMessage.value = ''

  try {
    await client.delete(`/events/${event.id}`)
    events.value = events.value.filter((item) => item.id !== event.id)
    successMessage.value = 'Evento eliminato con successo'
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Impossibile eliminare l\'evento'
    } else {
      errorMessage.value = 'Impossibile eliminare l\'evento'
    }
  } finally {
    deletingEventId.value = null
  }
}

onMounted(() => {
  void loadEvents()
})
</script>

<template>
  <StaffShell title="Eventi" subtitle="Elenco eventi con creazione rapida in mock locale per costruire il flusso staff.">
    <div class="page-toolbar toolbar-end">
      <button class="primary-button" type="button" @click="openModal">Nuovo evento</button>
    </div>

    <p v-if="successMessage" class="pill page-feedback">{{ successMessage }}</p>
    <p v-if="errorMessage" class="error-text page-feedback">{{ errorMessage }}</p>

    <div class="filter-bar">
      <div class="seg-tabs" role="tablist">
        <button
          v-for="tab in statusTabs"
          :key="tab.key"
          class="seg-tab"
          :class="{ active: statusFilter === tab.key }"
          type="button"
          role="tab"
          :aria-selected="statusFilter === tab.key"
          @click="statusFilter = tab.key"
        >
          {{ tab.label }}
          <span class="seg-count">{{ tab.count }}</span>
        </button>
      </div>

      <div class="filter-controls">
        <select v-model="typeFilter" class="filter-select" aria-label="Filtra per tipo">
          <option value="all">Tutti i tipi</option>
          <option value="tour_prevenzione">Tour prevenzione</option>
          <option value="raccolta_fondi">Raccolta fondi</option>
          <option value="altro">Altro</option>
        </select>
        <div class="search-field">
          <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></svg>
          <input v-model="searchQuery" type="search" placeholder="Cerca eventi…" />
        </div>
      </div>
    </div>

    <div v-if="isLoading" class="list-card empty-panel">
      <strong>Caricamento eventi...</strong>
      <p class="muted">Recupero dei dati mock dal backend locale.</p>
    </div>

    <div v-else-if="sortedFilteredEvents.length" class="event-table">
      <div class="event-thead">
        <button type="button" class="sort-head" @click="toggleSort('title')">Evento {{ sortIndicator('title') }}</button>
        <button type="button" class="sort-head" @click="toggleSort('type')">Tipo {{ sortIndicator('type') }}</button>
        <button type="button" class="sort-head" @click="toggleSort('starts_at')">Data {{ sortIndicator('starts_at') }}</button>
        <button type="button" class="sort-head ev-col-duration" @click="toggleSort('duration_hours')">Durata {{ sortIndicator('duration_hours') }}</button>
        <button type="button" class="sort-head" @click="toggleSort('location')">Luogo {{ sortIndicator('location') }}</button>
        <button type="button" class="sort-head ev-col-center" @click="toggleSort('slots_needed')">Posti {{ sortIndicator('slots_needed') }}</button>
        <button type="button" class="sort-head ev-col-state" @click="toggleSort('status')">Stato {{ sortIndicator('status') }}</button>
        <span class="ev-col-actions">Azioni</span>
      </div>

      <div
        v-for="event in sortedFilteredEvents"
        :key="event.id"
        class="event-trow"
        role="button"
        tabindex="0"
        @click="router.push(`/events/${event.id}`)"
        @keydown.enter="router.push(`/events/${event.id}`)"
        @keydown.space.prevent="router.push(`/events/${event.id}`)"
      >
        <span class="ev-identity">
          <strong>{{ event.title }}</strong>
          <span v-if="getEventNotes(event)" class="muted text-sm ev-notes">{{ getEventNotes(event) }}</span>
        </span>
        <span class="ev-type">{{ typeLabelMap[getEventType(event)] }}</span>
        <span class="ev-date">
          {{ formatDate(event.starts_at) }}
          <span class="muted text-xs">{{ formatTime(event.starts_at) }} – {{ formatTime(event.ends_at) }}</span>
        </span>
        <span class="ev-col-duration">{{ formatDuration(event.duration_hours) }}</span>
        <span class="ev-loc">{{ event.location }}</span>
        <span class="ev-col-center">{{ event.slots_needed }}</span>
        <span class="ev-col-state">
          <span class="pill" :class="`status-${event.status}`">{{ statusLabelMap[event.status] ?? event.status }}</span>
        </span>
        <span class="ev-col-actions">
          <button
            v-if="event.status === 'draft'"
            class="link-danger"
            type="button"
            :disabled="deletingEventId === event.id"
            @click.stop="deleteDraftEvent(event)"
            @keydown.enter.stop
            @keydown.space.stop
          >
            {{ deletingEventId === event.id ? 'Elimino...' : 'Elimina' }}
          </button>
        </span>
      </div>
    </div>

    <div v-else class="empty-state">
      <p class="muted">Nessun evento corrisponde ai filtri selezionati.</p>
      <button v-if="hasActiveFilters" class="secondary-button" type="button" @click="clearFilters">
        Azzera filtri
      </button>
      <button v-else class="primary-button" type="button" @click="openModal">Nuovo evento</button>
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
              <input v-model="form.date" type="date" lang="en-GB" required />
            </label>
            <label class="meta-field">
              <input v-model="form.start_time" type="time" lang="en-GB" step="60" required />
            </label>
            <label class="meta-field">
              <input v-model="form.end_time" type="time" lang="en-GB" step="60" required />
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

<style scoped>
.event-thead,
.event-trow {
  grid-template-columns: minmax(0, 2.2fr) minmax(0, 0.95fr) minmax(0, 1.15fr) 82px minmax(0, 1.05fr) 70px 130px 86px;
}

.ev-col-duration {
  white-space: nowrap;
}

.ev-col-actions {
  display: flex;
  justify-content: flex-end;
}

.sort-head {
  border: 0;
  background: transparent;
  text-align: left;
  color: inherit;
  font: inherit;
  text-transform: inherit;
  letter-spacing: inherit;
  padding: 0;
  cursor: pointer;
}

.link-danger {
  border: none;
  background: transparent;
  color: var(--accent);
  cursor: pointer;
  padding: 0;
}

.event-widget {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.6fr);
  gap: 0.85rem;
  padding: 0.9rem;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--accent-soft) 40%, transparent), transparent 42%),
    var(--surface);
}

.event-widget-date,
.event-clock {
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--paper);
  padding: 0.75rem 0.8rem;
}

.event-widget-date {
  display: grid;
  align-content: start;
  gap: 0.2rem;
}

.event-widget-label {
  color: var(--muted);
  font-size: 0.72rem;
  font-weight: 650;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.event-widget-date strong {
  font-size: 1.05rem;
  letter-spacing: 0.02em;
}

.event-widget-date small,
.event-clock small {
  color: var(--ink-soft);
  font-size: 0.78rem;
}

.event-widget-clocks {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}

.event-clock {
  display: grid;
  justify-items: center;
  gap: 0.45rem;
}

.event-clock-face {
  width: 100%;
  min-height: 78px;
  border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: linear-gradient(180deg, var(--surface-strong), var(--paper));
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.3rem;
  box-shadow: var(--shadow-sm);
}

.event-clock-unit {
  min-width: 2.35rem;
  height: 2.35rem;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--paper);
  border: 1px solid var(--line);
  font-size: 1.05rem;
  font-variant-numeric: tabular-nums;
}

.event-clock-sep {
  color: var(--muted);
  font-size: 1.1rem;
  font-weight: 700;
}

.ev-col-actions .link-danger:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

@media (max-width: 900px) {
  .event-widget {
    grid-template-columns: 1fr;
  }

  .event-widget-clocks {
    grid-template-columns: 1fr;
  }

  .event-trow {
    grid-template-areas:
      'identity state'
      'meta meta'
      'actions actions';
  }

  .ev-col-actions {
    grid-area: actions;
    justify-content: flex-start;
  }
}
</style>
