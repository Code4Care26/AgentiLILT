<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, ref } from 'vue'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'

type ReportTab = 'global' | 'volunteer'

type EventSummary = {
  id: string
  title: string
  location: string
  starts_at: string
  ends_at: string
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

const activeTab = ref<ReportTab>('global')
const volunteers = ref<Volunteer[]>([])
const events = ref<EventSummary[]>([])
const selectedVolunteerId = ref('')
const selectedVolunteerDetail = ref<VolunteerDetailResponse | null>(null)
const volunteerSearch = ref('')
const isLoading = ref(false)
const isVolunteerDetailLoading = ref(false)
const errorMessage = ref('')
const volunteerDetailError = ref('')

const reportTabs: Array<{ id: ReportTab; label: string }> = [
  { id: 'global', label: 'Globale' },
  { id: 'volunteer', label: 'Per volontario' },
]

const selectedVolunteer = computed(
  () => volunteers.value.find((volunteer) => volunteer.id === selectedVolunteerId.value) ?? null,
)

const activeVolunteers = computed(() => volunteers.value.filter((volunteer) => volunteer.assignment_count > 0))
const totalHours = computed(() => volunteers.value.reduce((sum, volunteer) => sum + volunteer.volunteered_hours, 0))
const totalAssignments = computed(() => volunteers.value.reduce((sum, volunteer) => sum + volunteer.assignment_count, 0))
const completedEventsCount = computed(() => events.value.filter((event) => event.status === 'completed').length)
const openEventsCount = computed(() => events.value.filter((event) => event.status === 'open').length)
const averageHours = computed(() => {
  if (activeVolunteers.value.length === 0) {
    return 0
  }
  return totalHours.value / activeVolunteers.value.length
})

const topVolunteers = computed(() =>
  [...volunteers.value]
    .sort((a, b) => b.volunteered_hours - a.volunteered_hours || b.assignment_count - a.assignment_count)
    .slice(0, 5),
)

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
const selectedVolunteerHours = computed(
  () => selectedVolunteer.value?.volunteered_hours ?? selectedVolunteerDetail.value?.volunteer.volunteered_hours ?? 0,
)

const formatDate = (value: string): string =>
  new Date(value).toLocaleDateString('it-IT', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })

const formatTime = (value: string): string =>
  new Date(value).toLocaleTimeString('it-IT', {
    hour: '2-digit',
    minute: '2-digit',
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
          <div class="muted">Partecipazioni</div>
          <div class="metric">{{ totalAssignments }}</div>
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
            <span>Volontario</span>
            <span class="report-col-center">Ore</span>
            <span class="report-col-center">Eventi</span>
            <span>Ultimo evento</span>
          </div>
          <button
            v-for="volunteer in topVolunteers"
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

          <div v-else-if="selectedVolunteerEvents.length" class="report-event-table">
            <div class="report-event-thead">
              <span>Evento</span>
              <span>Data</span>
              <span class="report-col-center">Ore</span>
              <span class="report-col-state">Stato</span>
            </div>
            <div v-for="group in selectedVolunteerEvents" :key="group.event_id" class="report-event-trow">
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
}
</style>
