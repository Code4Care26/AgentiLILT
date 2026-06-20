<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, ref } from 'vue'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'

type ReportTab = 'global' | 'volunteer'
type SharePlatform = 'facebook' | 'instagram' | 'whatsapp' | 'telegram'

type EventSummary = {
  id: string
  title: string
  location: string
  starts_at: string
  ends_at: string
  duration_hours: number
  slots_needed: number
  status: string
}

type Volunteer = {
  id: string
  full_name: string
  phone_e164: string
  email: string | null
  whatsapp_opt_in: boolean
  assignment_count: number
  volunteered_hours: number
  last_event_title: string | null
  last_event_at: string | null
}

type VolunteerGroupSummary = {
  event_id: string
  title: string
  location: string
  starts_at: string
  ends_at: string
  status: string
  slots_needed: number
  selected_count: number
}

type VolunteerDetailResponse = {
  volunteer: Volunteer
  associated_groups: VolunteerGroupSummary[]
  available_groups: VolunteerGroupSummary[]
}

type SortDirection = 'asc' | 'desc'
type TopVolunteerSortKey = 'full_name' | 'volunteered_hours' | 'assignment_count' | 'last_event_at'
type VolunteerEventSortKey = 'title' | 'starts_at' | 'hours' | 'status'

const activeTab = ref<ReportTab>('global')
const volunteers = ref<Volunteer[]>([])
const events = ref<EventSummary[]>([])
const selectedVolunteerId = ref('')
const selectedVolunteerDetail = ref<VolunteerDetailResponse | null>(null)
const volunteerSearch = ref('')
const isLoading = ref(false)
const isVolunteerDetailLoading = ref(false)
const isShareModalOpen = ref(false)
const errorMessage = ref('')
const volunteerDetailError = ref('')
const shareFeedback = ref('')
const shareDraft = ref('')
const topVolunteerSortKey = ref<TopVolunteerSortKey>('volunteered_hours')
const topVolunteerSortDirection = ref<SortDirection>('desc')
const volunteerEventSortKey = ref<VolunteerEventSortKey>('starts_at')
const volunteerEventSortDirection = ref<SortDirection>('desc')

const reportTabs: Array<{ id: ReportTab; label: string }> = [
  { id: 'global', label: 'Globale' },
  { id: 'volunteer', label: 'Per volontario' },
]

const selectedVolunteer = computed(
  () => volunteers.value.find((volunteer) => volunteer.id === selectedVolunteerId.value) ?? null,
)

const activeVolunteers = computed(() => volunteers.value.filter((volunteer) => volunteer.assignment_count > 0))
const totalVolunteerHours = computed(() => volunteers.value.reduce((sum, volunteer) => sum + volunteer.volunteered_hours, 0))
const totalHours = computed(() =>
  events.value
    .filter((event) => event.status === 'completed')
    .reduce((sum, event) => sum + event.duration_hours, 0),
)
const completedEventsCount = computed(() => events.value.filter((event) => event.status === 'completed').length)
const openEventsCount = computed(() => events.value.filter((event) => event.status === 'open').length)
const averageHours = computed(() => {
  if (activeVolunteers.value.length === 0) {
    return 0
  }
  return totalVolunteerHours.value / activeVolunteers.value.length
})

const shareText = computed(() => (
  `Il programma volontari LILT ha gia raccolto ${formatHours(totalHours.value)} ore di volontariato, `
  + `${activeVolunteers.value.length} volontari attivi, ${formatHours(totalVolunteerHours.value)} ore di lavoro complessive `
  + `e ${completedEventsCount.value} eventi completati. Ogni ora donata aiuta a portare prevenzione e cura piu vicino alle persone.`
))

const topVolunteers = computed(() =>
  [...volunteers.value]
    .sort((a, b) => b.volunteered_hours - a.volunteered_hours || b.assignment_count - a.assignment_count)
    .slice(0, 5),
)

const sortedTopVolunteers = computed(() => {
  const direction = topVolunteerSortDirection.value === 'asc' ? 1 : -1
  return [...topVolunteers.value].sort((a, b) => {
    if (topVolunteerSortKey.value === 'last_event_at') {
      const aValue = a.last_event_at ? new Date(a.last_event_at).getTime() : -Infinity
      const bValue = b.last_event_at ? new Date(b.last_event_at).getTime() : -Infinity
      return (aValue - bValue) * direction
    }

    const aValue = a[topVolunteerSortKey.value]
    const bValue = b[topVolunteerSortKey.value]

    if (typeof aValue === 'number' && typeof bValue === 'number') {
      return (aValue - bValue) * direction
    }

    return String(aValue).localeCompare(String(bValue), 'it-IT', { sensitivity: 'base' }) * direction
  })
})

const filteredVolunteers = computed(() => {
  const q = volunteerSearch.value.trim().toLowerCase()
  if (!q) {
    return volunteers.value
  }

  return volunteers.value.filter((volunteer) => {
    const haystack = `${volunteer.full_name} ${volunteer.phone_e164} ${volunteer.email ?? ''}`.toLowerCase()
    return haystack.includes(q)
  })
})

const selectedVolunteerEvents = computed(() => selectedVolunteerDetail.value?.associated_groups ?? [])
const sortedSelectedVolunteerEvents = computed(() => {
  const direction = volunteerEventSortDirection.value === 'asc' ? 1 : -1
  return [...selectedVolunteerEvents.value].sort((a, b) => {
    if (volunteerEventSortKey.value === 'hours') {
      return (groupHours(a) - groupHours(b)) * direction
    }

    if (volunteerEventSortKey.value === 'starts_at') {
      return (new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime()) * direction
    }

    const aValue = a[volunteerEventSortKey.value]
    const bValue = b[volunteerEventSortKey.value]
    return String(aValue).localeCompare(String(bValue), 'it-IT', { sensitivity: 'base' }) * direction
  })
})
const selectedVolunteerHours = computed(
  () => selectedVolunteer.value?.volunteered_hours ?? selectedVolunteerDetail.value?.volunteer.volunteered_hours ?? 0,
)

const toggleTopVolunteerSort = (key: TopVolunteerSortKey) => {
  if (topVolunteerSortKey.value === key) {
    topVolunteerSortDirection.value = topVolunteerSortDirection.value === 'asc' ? 'desc' : 'asc'
    return
  }

  topVolunteerSortKey.value = key
  topVolunteerSortDirection.value = key === 'volunteered_hours' || key === 'assignment_count' || key === 'last_event_at'
    ? 'desc'
    : 'asc'
}

const topVolunteerSortIndicator = (key: TopVolunteerSortKey) => {
  if (topVolunteerSortKey.value !== key) return ''
  return topVolunteerSortDirection.value === 'asc' ? '▲' : '▼'
}

const toggleVolunteerEventSort = (key: VolunteerEventSortKey) => {
  if (volunteerEventSortKey.value === key) {
    volunteerEventSortDirection.value = volunteerEventSortDirection.value === 'asc' ? 'desc' : 'asc'
    return
  }

  volunteerEventSortKey.value = key
  volunteerEventSortDirection.value = key === 'starts_at' || key === 'hours' ? 'desc' : 'asc'
}

const volunteerEventSortIndicator = (key: VolunteerEventSortKey) => {
  if (volunteerEventSortKey.value !== key) return ''
  return volunteerEventSortDirection.value === 'asc' ? '▲' : '▼'
}

const formatDate = (value: string): string =>
  new Date(value).toLocaleDateString('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })

const formatTime = (value: string): string =>
  new Date(value).toLocaleTimeString('it-IT', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

const formatHours = (value: number): string => {
  if (Number.isInteger(value)) {
    return String(value)
  }
  return value.toFixed(1).replace('.', ',')
}

const groupHours = (group: VolunteerGroupSummary): number => {
  const startsAt = new Date(group.starts_at).getTime()
  const endsAt = new Date(group.ends_at).getTime()
  return Math.max((endsAt - startsAt) / 3600000, 0)
}

const statusLabel = (status: string): string => {
  const labels: Record<string, string> = {
    draft: 'Bozza',
    open: 'Aperto',
    closed: 'Chiuso',
    completed: 'Completato',
  }
  return labels[status] ?? status
}

const readErrorMessage = (error: unknown, fallback: string): string => {
  if (axios.isAxiosError(error)) {
    return error.response?.data?.detail ?? fallback
  }
  return fallback
}

const sanitizeShareText = (value: string): string => {
  return value
    .replace(/<[^>]*>/g, '')
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, '')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
    .slice(0, 1200)
}

const resetShareDraft = () => {
  shareDraft.value = shareText.value
  shareFeedback.value = ''
}

const sanitizedShareDraft = computed(() => sanitizeShareText(shareDraft.value))

const openShareModal = () => {
  resetShareDraft()
  isShareModalOpen.value = true
}

const closeShareModal = () => {
  isShareModalOpen.value = false
}

const copyShareText = async () => {
  shareFeedback.value = ''
  const text = sanitizedShareDraft.value

  if (!text) {
    shareFeedback.value = 'Inserisci un testo da condividere'
    return
  }

  try {
    await navigator.clipboard.writeText(text)
    shareDraft.value = text
    shareFeedback.value = 'Testo copiato negli appunti'
  } catch {
    shareFeedback.value = 'Copia non disponibile in questo browser'
  }
}

const shareReport = async (platform: SharePlatform) => {
  const text = sanitizedShareDraft.value

  if (!text) {
    shareFeedback.value = 'Inserisci un testo da condividere'
    return
  }

  shareDraft.value = text
  const encodedText = encodeURIComponent(text)
  const pageUrl = encodeURIComponent(window.location.href)

  if (platform === 'facebook') {
    window.open(`https://www.facebook.com/sharer/sharer.php?u=${pageUrl}&quote=${encodedText}`, '_blank', 'noopener,noreferrer')
    return
  }

  if (platform === 'whatsapp') {
    window.open(`https://wa.me/?text=${encodedText}`, '_blank', 'noopener,noreferrer')
    return
  }

  if (platform === 'telegram') {
    window.open(`https://t.me/share/url?url=${pageUrl}&text=${encodedText}`, '_blank', 'noopener,noreferrer')
    return
  }

  await copyShareText()
  window.open('https://www.instagram.com/', '_blank', 'noopener,noreferrer')
}

const loadVolunteerDetail = async (volunteerId: string) => {
  isVolunteerDetailLoading.value = true
  volunteerDetailError.value = ''

  try {
    const response = await client.get<VolunteerDetailResponse>(`/volunteers/${volunteerId}/detail`)
    selectedVolunteerDetail.value = response.data
  } catch (error) {
    volunteerDetailError.value = readErrorMessage(error, 'Impossibile caricare il report del volontario')
  } finally {
    isVolunteerDetailLoading.value = false
  }
}

const selectVolunteer = (volunteerId: string) => {
  selectedVolunteerId.value = volunteerId
  selectedVolunteerDetail.value = null
  void loadVolunteerDetail(volunteerId)
}

const loadReports = async () => {
  isLoading.value = true
  errorMessage.value = ''

  try {
    const [volunteersResponse, eventsResponse] = await Promise.all([
      client.get<Volunteer[]>('/volunteers'),
      client.get<EventSummary[]>('/events'),
    ])
    volunteers.value = volunteersResponse.data
    events.value = eventsResponse.data

    const firstVolunteer = volunteersResponse.data[0]
    if (firstVolunteer) {
      selectedVolunteerId.value = firstVolunteer.id
      await loadVolunteerDetail(firstVolunteer.id)
    }
  } catch (error) {
    errorMessage.value = readErrorMessage(error, 'Impossibile caricare i report ore')
  } finally {
    isLoading.value = false
  }
}

onMounted(() => {
  void loadReports()
})
</script>

<template>
  <StaffShell title="Report ore" subtitle="Statistiche aggregate e riepilogo ore per singolo volontario.">
    <p v-if="errorMessage" class="alert alert--error report-alert">
      <span class="alert-icon">!</span>
      <span>{{ errorMessage }}</span>
    </p>

    <div class="report-tabs" role="tablist" aria-label="Report ore">
      <button
        v-for="tab in reportTabs"
        :key="tab.id"
        class="report-tab"
        :class="{ active: activeTab === tab.id }"
        type="button"
        role="tab"
        :aria-selected="activeTab === tab.id"
        @click="activeTab = tab.id"
      >
        {{ tab.label }}
      </button>
    </div>

    <div v-if="isLoading" class="list-card empty-panel">
      <strong>Caricamento report...</strong>
      <p class="muted">Recupero ore, volontari ed eventi dal backend.</p>
    </div>

    <template v-else-if="activeTab === 'global'">
      <div class="report-global-toolbar">
        <div>
          <h2>Reportistica globale</h2>
          <p class="muted text-xs">Statistiche pronte per valorizzare il programma di volontariato</p>
        </div>
        <button class="primary-button" type="button" @click="openShareModal">
          Condividi
        </button>
      </div>

      <div class="stats-grid report-stats-grid">
        <article class="stat-card report-stat-card">
          <div class="muted">Ore totali</div>
          <div class="metric">{{ formatHours(totalHours) }}</div>
        </article>
        <article class="stat-card report-stat-card">
          <div class="muted">Volontari attivi</div>
          <div class="metric">{{ activeVolunteers.length }}</div>
        </article>
        <article class="stat-card report-stat-card">
          <div class="muted">Ore di lavoro complessive</div>
          <div class="metric">{{ formatHours(totalVolunteerHours) }}</div>
        </article>
        <article class="stat-card report-stat-card">
          <div class="muted">Media ore attivi</div>
          <div class="metric">{{ formatHours(averageHours) }}</div>
        </article>
        <article class="stat-card report-stat-card">
          <div class="muted">Eventi completati</div>
          <div class="metric">{{ completedEventsCount }}</div>
        </article>
        <article class="stat-card report-stat-card">
          <div class="muted">Eventi aperti</div>
          <div class="metric">{{ openEventsCount }}</div>
        </article>
      </div>

      <section class="surface-panel report-panel">
        <header class="panel-header">
          <div>
            <h2>Volontari con piu ore</h2>
            <p class="muted text-xs">Classifica basata sulle assegnazioni evento registrate</p>
          </div>
        </header>

        <div v-if="topVolunteers.length" class="report-table">
          <div class="report-thead">
            <button type="button" class="sort-head" @click="toggleTopVolunteerSort('full_name')">Volontario {{ topVolunteerSortIndicator('full_name') }}</button>
            <button type="button" class="sort-head report-col-center" @click="toggleTopVolunteerSort('volunteered_hours')">Ore {{ topVolunteerSortIndicator('volunteered_hours') }}</button>
            <button type="button" class="sort-head report-col-center" @click="toggleTopVolunteerSort('assignment_count')">Eventi {{ topVolunteerSortIndicator('assignment_count') }}</button>
            <button type="button" class="sort-head" @click="toggleTopVolunteerSort('last_event_at')">Ultimo evento {{ topVolunteerSortIndicator('last_event_at') }}</button>
          </div>
          <button
            v-for="volunteer in sortedTopVolunteers"
            :key="volunteer.id"
            class="report-trow"
            type="button"
            @click="activeTab = 'volunteer'; selectVolunteer(volunteer.id)"
          >
            <span class="report-identity">
              <strong>{{ volunteer.full_name }}</strong>
              <span class="muted text-xs">{{ volunteer.phone_e164 }}</span>
            </span>
            <span class="report-col-center">{{ formatHours(volunteer.volunteered_hours) }}</span>
            <span class="report-col-center">{{ volunteer.assignment_count }}</span>
            <span class="report-last-event">
              {{ volunteer.last_event_title || 'Nessun evento' }}
              <span v-if="volunteer.last_event_at" class="muted text-xs">{{ formatDate(volunteer.last_event_at) }}</span>
            </span>
          </button>
        </div>

        <div v-else class="empty-state">
          <p class="muted">Nessun dato ore disponibile.</p>
        </div>
      </section>
    </template>

    <template v-else>
      <div class="report-volunteer-layout">
        <aside class="surface-panel report-picker">
          <header class="panel-header panel-header--compact">
            <div>
              <h2>Volontari</h2>
              <p class="muted text-xs">{{ volunteers.length }} contatti</p>
            </div>
          </header>

          <div class="report-picker-search">
            <div class="search-field">
              <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></svg>
              <input v-model="volunteerSearch" type="search" placeholder="Cerca volontario..." />
            </div>
          </div>

          <div class="report-volunteer-list">
            <button
              v-for="volunteer in filteredVolunteers"
              :key="volunteer.id"
              class="report-volunteer-option"
              :class="{ active: selectedVolunteerId === volunteer.id }"
              type="button"
              @click="selectVolunteer(volunteer.id)"
            >
              <span>
                <strong>{{ volunteer.full_name }}</strong>
                <span class="muted text-xs">{{ formatHours(volunteer.volunteered_hours) }} ore</span>
              </span>
              <span class="pill">{{ volunteer.assignment_count }}</span>
            </button>
          </div>
        </aside>

        <section class="surface-panel report-panel report-detail-panel">
          <header class="panel-header">
            <div>
              <h2>{{ selectedVolunteer?.full_name || 'Seleziona volontario' }}</h2>
              <p v-if="selectedVolunteer" class="muted text-xs">{{ selectedVolunteer.phone_e164 }}</p>
            </div>
            <span v-if="selectedVolunteer" class="pill" :class="selectedVolunteer.whatsapp_opt_in ? 'pill--success' : 'pill--danger'">
              {{ selectedVolunteer.whatsapp_opt_in ? 'WhatsApp attivo' : 'WhatsApp non attivo' }}
            </span>
          </header>

          <p v-if="volunteerDetailError" class="alert alert--error panel-feedback">
            <span class="alert-icon">!</span>
            <span>{{ volunteerDetailError }}</span>
          </p>

          <div v-if="selectedVolunteer" class="report-mini-stats">
            <article>
              <span class="muted">Ore totali</span>
              <strong>{{ formatHours(selectedVolunteerHours) }}</strong>
            </article>
            <article>
              <span class="muted">Eventi</span>
              <strong>{{ selectedVolunteer.assignment_count }}</strong>
            </article>
            <article>
              <span class="muted">Ultimo evento</span>
              <strong>{{ selectedVolunteer.last_event_title || 'Nessuno' }}</strong>
            </article>
          </div>

          <div v-if="isVolunteerDetailLoading" class="empty-state">
            <p class="muted">Caricamento dettaglio volontario...</p>
          </div>

          <div v-else-if="sortedSelectedVolunteerEvents.length" class="report-event-table">
            <div class="report-event-thead">
              <button type="button" class="sort-head" @click="toggleVolunteerEventSort('title')">Evento {{ volunteerEventSortIndicator('title') }}</button>
              <button type="button" class="sort-head" @click="toggleVolunteerEventSort('starts_at')">Data {{ volunteerEventSortIndicator('starts_at') }}</button>
              <button type="button" class="sort-head report-col-center" @click="toggleVolunteerEventSort('hours')">Ore {{ volunteerEventSortIndicator('hours') }}</button>
              <button type="button" class="sort-head report-col-state" @click="toggleVolunteerEventSort('status')">Stato {{ volunteerEventSortIndicator('status') }}</button>
            </div>
            <div v-for="group in sortedSelectedVolunteerEvents" :key="group.event_id" class="report-event-trow">
              <span class="report-identity">
                <strong>{{ group.title }}</strong>
                <span class="muted text-xs">{{ group.location }}</span>
              </span>
              <span class="report-date">
                {{ formatDate(group.starts_at) }}
                <span class="muted text-xs">{{ formatTime(group.starts_at) }} - {{ formatTime(group.ends_at) }}</span>
              </span>
              <span class="report-col-center">{{ formatHours(groupHours(group)) }}</span>
              <span class="report-col-state">
                <span class="pill" :class="`status-${group.status}`">{{ statusLabel(group.status) }}</span>
              </span>
            </div>
          </div>

          <div v-else class="empty-state">
            <p class="muted">Nessun evento associato a questo volontario.</p>
          </div>
        </section>
      </div>
    </template>

    <div v-if="isShareModalOpen" class="modal-backdrop" role="dialog" aria-modal="true" @click.self="closeShareModal">
      <section class="modal-sheet report-share-modal">
        <header class="modal-head">
          <div>
            <strong>Condividi report volontariato</strong>
            <p class="muted">Scegli una piattaforma o copia il testo.</p>
          </div>
          <button class="modal-close" type="button" aria-label="Chiudi" @click="closeShareModal">x</button>
        </header>

        <div class="report-share-body">
          <div class="report-share-preview">
            <div class="report-share-editor-head">
              <span class="composer-label">Testo anteprima</span>
              <button class="ghost-button ghost-button--xs" type="button" @click="resetShareDraft">
                Ripristina
              </button>
            </div>
            <textarea
              v-model="shareDraft"
              class="report-share-textarea"
              rows="6"
              maxlength="1200"
              aria-label="Testo anteprima di condivisione"
            />
            <div class="report-share-meta">
              <span>{{ sanitizedShareDraft.length }}/1200 caratteri</span>
              <span v-if="shareDraft !== sanitizedShareDraft">Il testo verra ripulito prima della condivisione</span>
            </div>
          </div>

          <div class="report-share-actions" aria-label="Metodi di condivisione">
            <button class="secondary-button share-action" type="button" @click="shareReport('facebook')">
              Facebook
            </button>
            <button class="secondary-button share-action" type="button" @click="shareReport('instagram')">
              Instagram
            </button>
            <button class="secondary-button share-action" type="button" @click="shareReport('whatsapp')">
              WhatsApp
            </button>
            <button class="secondary-button share-action" type="button" @click="shareReport('telegram')">
              Telegram
            </button>
          </div>

          <div class="modal-actions preview-actions">
            <p v-if="shareFeedback" class="muted">{{ shareFeedback }}</p>
            <button class="ghost-button" type="button" @click="copyShareText">Copia testo</button>
          </div>
        </div>
      </section>
    </div>
  </StaffShell>
</template>

<style scoped>
.report-alert {
  margin-bottom: 1rem;
}

.report-tabs {
  display: inline-flex;
  align-items: center;
  gap: 0.15rem;
  padding: 0.2rem;
  margin-bottom: 1rem;
  background: var(--surface-strong);
  border: 1px solid var(--line);
  border-radius: var(--radius);
}

.report-tab {
  border: 0;
  border-radius: var(--radius-sm);
  padding: 0.36rem 0.75rem;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  font-size: 0.84rem;
  font-weight: 500;
}

.report-tab.active {
  background: var(--paper);
  color: var(--ink);
  box-shadow: var(--shadow-sm);
}

.report-global-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1rem;
}

.report-global-toolbar h2 {
  margin: 0;
}

.report-stats-grid {
  grid-template-columns: repeat(6, minmax(0, 1fr));
}

.report-stat-card .metric {
  font-size: 1.55rem;
}

.report-panel,
.report-picker {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--container);
  overflow: hidden;
}

.report-panel {
  margin-top: 1rem;
}

.report-table,
.report-event-table {
  display: grid;
}

.report-thead,
.report-trow,
.report-event-thead,
.report-event-trow {
  display: grid;
  align-items: center;
  gap: 0.75rem;
  padding: 0.65rem 1rem;
}

.report-thead,
.report-trow {
  grid-template-columns: minmax(0, 1.6fr) 80px 80px minmax(0, 1.4fr);
}

.report-event-thead,
.report-event-trow {
  grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr) 80px 120px;
}

.report-thead,
.report-event-thead {
  background: var(--surface-strong);
  border-bottom: 1px solid var(--line);
  color: var(--muted);
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.report-trow {
  width: 100%;
  border: 0;
  border-bottom: 1px solid var(--line);
  background: transparent;
  cursor: pointer;
  font: inherit;
  text-align: left;
}

.report-event-trow {
  border-bottom: 1px solid var(--line);
}

.report-trow:last-child,
.report-event-trow:last-child {
  border-bottom: 0;
}

.report-trow:hover {
  background: var(--surface-hover);
}

.report-identity,
.report-last-event,
.report-date {
  display: flex;
  flex-direction: column;
  gap: 0.08rem;
  min-width: 0;
  color: var(--ink-soft);
  font-size: 0.85rem;
}

.report-identity strong,
.report-last-event,
.report-date {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.report-identity strong {
  color: var(--ink);
  font-size: 0.88rem;
  font-weight: 550;
}

.report-col-center {
  text-align: center;
  font-variant-numeric: tabular-nums;
}

.report-col-state {
  display: flex;
  justify-content: flex-end;
}

.report-volunteer-layout {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 1rem;
}

.report-picker-search {
  padding: 0.75rem;
  border-bottom: 1px solid var(--line);
}

.report-picker-search .search-field {
  width: 100%;
  min-width: 0;
}

.report-volunteer-list {
  display: grid;
  max-height: 520px;
  overflow-y: auto;
}

.report-volunteer-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.7rem;
  border: 0;
  border-bottom: 1px solid var(--line);
  padding: 0.7rem 0.75rem;
  background: transparent;
  cursor: pointer;
  text-align: left;
  font: inherit;
}

.report-volunteer-option:hover,
.report-volunteer-option.active {
  background: var(--surface-hover);
}

.report-volunteer-option.active {
  box-shadow: inset 2px 0 0 var(--accent);
}

.report-volunteer-option > span:first-child {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.report-detail-panel {
  margin-top: 0;
}

.report-mini-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.75rem;
  padding: 0.85rem 1rem;
  border-bottom: 1px solid var(--line);
}

.report-mini-stats article {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  padding: 0.7rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface);
}

.report-mini-stats strong {
  font-size: 1rem;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.report-share-modal {
  width: min(100%, 620px);
}

.report-share-body {
  display: grid;
  gap: 1rem;
  padding: 1rem 1.25rem 1.25rem;
}

.report-share-preview {
  display: grid;
  gap: 0.45rem;
  padding: 0.85rem;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
}

.report-share-editor-head,
.report-share-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.report-share-textarea {
  width: 100%;
  min-height: 136px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  padding: 0.65rem 0.75rem;
  background: var(--paper);
  color: var(--ink-soft);
  line-height: 1.55;
  resize: vertical;
}

.report-share-textarea:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-ring);
}

.report-share-meta {
  color: var(--muted);
  font-size: 0.76rem;
}

.report-share-actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.6rem;
}

.share-action {
  min-height: 42px;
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

@media (max-width: 1100px) {
  .report-stats-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 860px) {
  .report-volunteer-layout,
  .report-stats-grid,
  .report-mini-stats {
    grid-template-columns: 1fr;
  }

  .report-thead,
  .report-event-thead {
    display: none;
  }

  .report-trow,
  .report-event-trow {
    grid-template-columns: minmax(0, 1fr) auto;
    row-gap: 0.45rem;
  }

  .report-volunteer-list {
    max-height: 300px;
  }

  .report-global-toolbar,
  .modal-actions.preview-actions {
    align-items: stretch;
    flex-direction: column;
  }

  .report-share-actions {
    grid-template-columns: 1fr;
  }
}
</style>
