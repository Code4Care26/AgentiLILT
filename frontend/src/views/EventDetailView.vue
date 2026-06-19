<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'

type EventRead = {
  id: string
  title: string
  description: string | null
  location: string
  starts_at: string
  ends_at: string
  slots_needed: number
  status: string
  created_at: string
  updated_at: string
}

type Volunteer = {
  id: string
  full_name: string
  phone_e164: string
  email: string | null
  whatsapp_opt_in: boolean
}

type InvitationRead = {
  id: string
  volunteer_id: string
  response: 'pending' | 'accepted' | 'declined'
  note: string | null
  responded_at: string | null
  expires_at: string
  signed_token: string
  response_url: string
}

type FinalVolunteer = {
  id: string
  event_id: string
  volunteer_id: string
}

type VolunteerState = 'invited' | 'available' | 'unavailable' | 'staffed'

type VolunteerRow = {
  volunteer: Volunteer
  invitation: InvitationRead
  state: VolunteerState
}

const route = useRoute()
const router = useRouter()
const eventId = String(route.params.id)

const event = ref<EventRead | null>(null)
const invitations = ref<InvitationRead[]>([])
const volunteers = ref<Volunteer[]>([])
const finalVolunteerIds = ref<Set<string>>(new Set())

const isLoadingEvent = ref(false)
const isLoadingInvitations = ref(false)
const isLoadingVolunteers = ref(false)
const isStaffing = ref(false)

const eventError = ref('')
const tableError = ref('')
const tableSuccess = ref('')

const statusLabelMap: Record<string, string> = {
  draft: 'Bozza',
  open: 'Aperto',
  closed: 'Chiuso',
  completed: 'Completato',
}

const stateMeta: Record<VolunteerState, { label: string; pill: string }> = {
  invited: { label: 'Invitato', pill: '' },
  available: { label: 'Disponibile', pill: 'pill--success' },
  unavailable: { label: 'Non disponibile', pill: 'pill--danger' },
  staffed: { label: 'In staff', pill: 'pill--accent' },
}

const formatDate = (value: string) =>
  new Date(value).toLocaleDateString('it-IT', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })

const formatTime = (value: string) =>
  new Date(value).toLocaleTimeString('it-IT', { hour: '2-digit', minute: '2-digit' })

const formatDateTime = (value: string) =>
  new Date(value).toLocaleString('it-IT', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })

const typeLabelMap: Record<string, string> = {
  tour_prevenzione: 'Tour prevenzione',
  raccolta_fondi: 'Raccolta fondi',
  altro: 'Altro',
}

const eventType = computed(() => {
  const [type] = event.value?.description?.split('\n', 1) ?? []
  return type && typeLabelMap[type] ? type : 'altro'
})

const eventNotes = computed(() => {
  const [, ...notes] = event.value?.description?.split('\n') ?? []
  return notes.join('\n').trim()
})

// ── Volunteer rows derived from invitations ────────────────────────────────────

const volunteerById = (id: string) => volunteers.value.find((v) => v.id === id)

const rows = computed<VolunteerRow[]>(() =>
  invitations.value
    .map((inv) => {
      const volunteer = volunteerById(inv.volunteer_id)
      if (!volunteer) return null
      let state: VolunteerState = 'invited'
      if (finalVolunteerIds.value.has(inv.volunteer_id)) state = 'staffed'
      else if (inv.response === 'accepted') state = 'available'
      else if (inv.response === 'declined') state = 'unavailable'
      return { volunteer, invitation: inv, state }
    })
    .filter((r): r is VolunteerRow => r !== null),
)

const counts = computed(() => {
  const c = { invited: 0, available: 0, unavailable: 0, staffed: 0 }
  rows.value.forEach((r) => { c[r.state] += 1 })
  return c
})

// ── Selection + bulk actions ───────────────────────────────────────────────────

const selectedIds = ref<Set<string>>(new Set())

const allSelected = computed(() =>
  rows.value.length > 0 && rows.value.every((r) => selectedIds.value.has(r.volunteer.id)),
)

const toggleSelectAll = () => {
  if (allSelected.value) {
    selectedIds.value = new Set()
  } else {
    selectedIds.value = new Set(rows.value.map((r) => r.volunteer.id))
  }
}

const toggleRow = (id: string) => {
  const next = new Set(selectedIds.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  selectedIds.value = next
}

const selectedRows = computed(() => rows.value.filter((r) => selectedIds.value.has(r.volunteer.id)))

const canStaffSelection = computed(() =>
  selectedRows.value.length > 0 && selectedRows.value.every((r) => r.state === 'available'),
)

const canUnstaffSelection = computed(() =>
  selectedRows.value.length > 0 && selectedRows.value.every((r) => r.state === 'staffed'),
)

const persistStaff = async (ids: string[]) => {
  isStaffing.value = true
  tableError.value = ''
  tableSuccess.value = ''
  try {
    const r = await client.put<FinalVolunteer[]>(`/events/${eventId}/final-volunteers`, {
      volunteer_ids: ids,
    })
    finalVolunteerIds.value = new Set(r.data.map((f) => f.volunteer_id))
    selectedIds.value = new Set()
    return true
  } catch (error) {
    if (axios.isAxiosError(error)) {
      tableError.value = error.response?.data?.detail ?? 'Errore aggiornamento staff'
    } else {
      tableError.value = 'Errore aggiornamento staff'
    }
    return false
  } finally {
    isStaffing.value = false
  }
}

const staffSelected = async () => {
  if (!canStaffSelection.value) return
  const target = new Set(finalVolunteerIds.value)
  selectedRows.value.forEach((r) => target.add(r.volunteer.id))
  if (event.value && target.size > event.value.slots_needed) {
    tableError.value = `Massimo ${event.value.slots_needed} volontari in staff.`
    return
  }
  const ok = await persistStaff([...target])
  if (ok) tableSuccess.value = 'Volontari aggiunti allo staff.'
}

const unstaffSelected = async () => {
  if (!canUnstaffSelection.value) return
  const removeIds = new Set(selectedRows.value.map((r) => r.volunteer.id))
  const target = [...finalVolunteerIds.value].filter((id) => !removeIds.has(id))
  const ok = await persistStaff(target)
  if (ok) tableSuccess.value = 'Volontari rimossi dallo staff.'
}

const staffOne = async (row: VolunteerRow) => {
  const target = new Set(finalVolunteerIds.value)
  target.add(row.volunteer.id)
  if (event.value && target.size > event.value.slots_needed) {
    tableError.value = `Massimo ${event.value.slots_needed} volontari in staff.`
    return
  }
  await persistStaff([...target])
}

const unstaffOne = async (row: VolunteerRow) => {
  const target = [...finalVolunteerIds.value].filter((id) => id !== row.volunteer.id)
  await persistStaff(target)
}

// ── Invite modal ───────────────────────────────────────────────────────────────

const isInviteOpen = ref(false)
const inviteSelectedIds = ref<Set<string>>(new Set())
const isSendingInvitations = ref(false)
const inviteError = ref('')

const invitedVolunteerIds = computed(() => new Set(invitations.value.map((i) => i.volunteer_id)))

const uninvitedVolunteers = computed(() =>
  volunteers.value.filter((v) => !invitedVolunteerIds.value.has(v.id)),
)

const openInvite = () => {
  inviteSelectedIds.value = new Set()
  inviteError.value = ''
  isInviteOpen.value = true
}

const closeInvite = () => {
  isInviteOpen.value = false
}

const toggleInvite = (id: string) => {
  const next = new Set(inviteSelectedIds.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  inviteSelectedIds.value = next
}

const sendInvitations = async () => {
  if (inviteSelectedIds.value.size === 0) return
  isSendingInvitations.value = true
  inviteError.value = ''
  try {
    const r = await client.post<InvitationRead[]>(`/events/${eventId}/invitations`, {
      volunteer_ids: [...inviteSelectedIds.value],
    })
    const existing = new Set(invitations.value.map((i) => i.id))
    r.data.forEach((inv) => {
      if (!existing.has(inv.id)) invitations.value.unshift(inv)
    })
    tableSuccess.value = `${r.data.length} invito/i inviato/i con successo.`
    closeInvite()
  } catch (error) {
    if (axios.isAxiosError(error)) {
      inviteError.value = error.response?.data?.detail ?? 'Errore nell\'invio degli inviti'
    } else {
      inviteError.value = 'Errore nell\'invio degli inviti'
    }
  } finally {
    isSendingInvitations.value = false
  }
}

// ── Loaders ────────────────────────────────────────────────────────────────────

const loadEvent = async () => {
  isLoadingEvent.value = true
  eventError.value = ''
  try {
    const r = await client.get<EventRead>(`/events/${eventId}`)
    event.value = r.data
  } catch (error) {
    if (axios.isAxiosError(error)) {
      eventError.value = error.response?.data?.detail ?? 'Evento non trovato'
    } else {
      eventError.value = 'Errore nel caricamento'
    }
  } finally {
    isLoadingEvent.value = false
  }
}

const loadInvitations = async () => {
  isLoadingInvitations.value = true
  try {
    const r = await client.get<InvitationRead[]>(`/events/${eventId}/invitations`)
    invitations.value = r.data
  } finally {
    isLoadingInvitations.value = false
  }
}

const loadVolunteers = async () => {
  isLoadingVolunteers.value = true
  try {
    const r = await client.get<Volunteer[]>('/volunteers')
    volunteers.value = r.data
  } finally {
    isLoadingVolunteers.value = false
  }
}

const loadFinalVolunteers = async () => {
  try {
    const r = await client.get<FinalVolunteer[]>(`/events/${eventId}/final-volunteers`)
    finalVolunteerIds.value = new Set(r.data.map((f) => f.volunteer_id))
  } catch {
    finalVolunteerIds.value = new Set()
  }
}

onMounted(async () => {
  await Promise.all([loadEvent(), loadInvitations(), loadVolunteers(), loadFinalVolunteers()])
})
</script>

<template>
  <StaffShell :title="event?.title ?? 'Dettaglio evento'" subtitle="Gestisci dettagli, inviti e staff dei volontari.">
    <div class="page-toolbar">
      <button class="secondary-button" type="button" @click="router.push('/events')">
        ← Torna agli eventi
      </button>
      <span v-if="event" class="pill">{{ statusLabelMap[event.status] ?? event.status }}</span>
    </div>

    <p v-if="eventError" class="error-text page-feedback">{{ eventError }}</p>

    <div v-if="event" class="detail-layout">
      <!-- Main column: volunteers table -->
      <div class="detail-main">
        <section class="surface-panel">
          <div class="panel-header">
            <div class="title-with-stats">
              <span class="section-title">Volontari</span>
              <div class="stat-chips">
                <span class="pill">{{ counts.invited }} invitati</span>
                <span class="pill pill--success">{{ counts.available }} disponibili</span>
                <span class="pill pill--danger">{{ counts.unavailable }} non disp.</span>
                <span class="pill pill--accent">{{ counts.staffed }} in staff</span>
              </div>
            </div>
            <button class="primary-button" type="button" @click="openInvite">
              + Invita volontari
            </button>
          </div>

          <!-- Bulk action bar -->
          <transition name="fade">
            <div v-if="selectedIds.size > 0" class="bulk-bar">
              <span class="bulk-count">{{ selectedIds.size }} selezionati</span>
              <div class="bulk-actions">
                <button
                  class="secondary-button"
                  type="button"
                  :disabled="!canStaffSelection || isStaffing"
                  :title="canStaffSelection ? '' : 'Solo i volontari disponibili possono essere messi in staff'"
                  @click="staffSelected"
                >
                  Metti in staff
                </button>
                <button
                  class="secondary-button"
                  type="button"
                  :disabled="!canUnstaffSelection || isStaffing"
                  @click="unstaffSelected"
                >
                  Rimuovi dallo staff
                </button>
                <button class="ghost-button ghost-button--xs" type="button" @click="selectedIds = new Set()">
                  Annulla
                </button>
              </div>
            </div>
          </transition>

          <p v-if="tableSuccess" class="pill pill--success panel-feedback">{{ tableSuccess }}</p>
          <p v-if="tableError" class="error-text panel-feedback">{{ tableError }}</p>

          <div v-if="isLoadingInvitations" class="muted panel-pad">Caricamento…</div>

          <div v-else-if="rows.length" class="vol-table vol-table--flush">
            <div class="vol-thead">
              <label class="vol-check">
                <input type="checkbox" :checked="allSelected" @change="toggleSelectAll" />
              </label>
              <span>Volontario</span>
              <span class="vol-col-state">Stato</span>
              <span class="vol-col-actions">Azioni</span>
            </div>

            <div
              v-for="row in rows"
              :key="row.volunteer.id"
              class="vol-trow"
              :class="{ selected: selectedIds.has(row.volunteer.id) }"
            >
              <label class="vol-check">
                <input
                  type="checkbox"
                  :checked="selectedIds.has(row.volunteer.id)"
                  @change="toggleRow(row.volunteer.id)"
                />
              </label>
              <div class="vol-identity">
                <strong>{{ row.volunteer.full_name }}</strong>
                <span class="muted text-sm">{{ row.volunteer.phone_e164 }}</span>
                <span v-if="row.invitation.responded_at" class="muted text-xs">
                  Risposto: {{ formatDateTime(row.invitation.responded_at) }}
                </span>
              </div>
              <div class="vol-col-state">
                <span :class="['pill', stateMeta[row.state].pill]">{{ stateMeta[row.state].label }}</span>
              </div>
              <div class="vol-col-actions">
                <button
                  v-if="row.state === 'available'"
                  class="ghost-button ghost-button--xs"
                  type="button"
                  :disabled="isStaffing"
                  @click="staffOne(row)"
                >
                  Metti in staff
                </button>
                <button
                  v-else-if="row.state === 'staffed'"
                  class="ghost-button ghost-button--xs"
                  type="button"
                  :disabled="isStaffing"
                  @click="unstaffOne(row)"
                >
                  Rimuovi
                </button>
                <a :href="row.invitation.response_url" target="_blank" class="link-small">Link →</a>
              </div>
            </div>
          </div>

          <div v-else class="empty-state">
            <p class="muted">Nessun volontario invitato ancora.</p>
            <button class="primary-button" type="button" @click="openInvite">+ Invita volontari</button>
          </div>
        </section>
      </div>

      <!-- Right rail: event properties (Linear-style) -->
      <aside class="detail-rail">
        <div class="rail-group">
          <span class="rail-label">Proprietà</span>
          <div class="rail-row">
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9" /></svg>
            <span class="rail-value">{{ statusLabelMap[event.status] ?? event.status }}</span>
          </div>
          <div class="rail-row">
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7h18M3 12h18M3 17h18" /></svg>
            <span class="rail-value">{{ typeLabelMap[eventType] }}</span>
          </div>
          <div class="rail-row">
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" /><path d="M16 2v4M8 2v4M3 10h18" /></svg>
            <span class="rail-value">{{ formatDate(event.starts_at) }}</span>
          </div>
          <div class="rail-row">
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
            <span class="rail-value">{{ formatTime(event.starts_at) }} – {{ formatTime(event.ends_at) }}</span>
          </div>
          <div class="rail-row">
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 6-9 12-9 12s-9-6-9-12a9 9 0 0 1 18 0z" /><circle cx="12" cy="10" r="3" /></svg>
            <span class="rail-value">{{ event.location }}</span>
          </div>
        </div>

        <div class="rail-group">
          <span class="rail-label">Staff</span>
          <div class="rail-row">
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /></svg>
            <span class="rail-value">
              <span class="staff-count" :class="{ full: counts.staffed >= event.slots_needed }">
                {{ counts.staffed }} / {{ event.slots_needed }}
              </span>
              <span class="rail-muted">posti</span>
            </span>
          </div>
          <button class="rail-row rail-row--button" type="button" @click="openInvite">
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14" /></svg>
            <span class="rail-value rail-action">Invita volontari</span>
          </button>
        </div>

        <div class="rail-group">
          <span class="rail-label">Candidature</span>
          <div class="rail-row">
            <span class="rail-dot rail-dot--success" aria-hidden="true" />
            <span class="rail-value">Adesioni</span>
            <span class="rail-count">{{ counts.available + counts.staffed }}</span>
          </div>
          <div class="rail-row">
            <span class="rail-dot" aria-hidden="true" />
            <span class="rail-value">In attesa</span>
            <span class="rail-count">{{ counts.invited }}</span>
          </div>
          <div class="rail-row">
            <span class="rail-dot rail-dot--danger" aria-hidden="true" />
            <span class="rail-value">Non disponibili</span>
            <span class="rail-count">{{ counts.unavailable }}</span>
          </div>
        </div>

        <div v-if="eventNotes" class="rail-group">
          <span class="rail-label">Note</span>
          <p class="rail-note">{{ eventNotes }}</p>
        </div>

        <div class="rail-group">
          <span class="rail-label">Attività</span>
          <div class="rail-row">
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
            <span class="rail-value rail-muted">Creato {{ formatDateTime(event.created_at) }}</span>
          </div>
        </div>
      </aside>
    </div>

    <!-- Invite modal -->
    <div v-if="isInviteOpen" class="modal-backdrop" @click.self="closeInvite">
      <section class="modal-sheet modal-sheet--sm">
        <header class="modal-head">
          <div class="breadcrumb">
            <span>Volontari</span>
            <span class="sep">/</span>
            <span class="breadcrumb-active">Invita</span>
          </div>
          <button class="modal-close" type="button" aria-label="Chiudi" @click="closeInvite">×</button>
        </header>

        <div class="modal-scroll">
          <p v-if="isLoadingVolunteers" class="muted muted-line">Caricamento…</p>
          <p v-else-if="uninvitedVolunteers.length === 0" class="muted muted-line">
            Tutti i volontari sono già stati invitati.
          </p>
          <ul v-else class="list invite-list">
            <li
              v-for="vol in uninvitedVolunteers"
              :key="vol.id"
              class="volunteer-row"
              :class="{ selected: inviteSelectedIds.has(vol.id) }"
              @click="toggleInvite(vol.id)"
            >
              <div>
                <strong>{{ vol.full_name }}</strong>
                <p class="muted text-sm">{{ vol.phone_e164 }}</p>
              </div>
              <div class="header-actions">
                <span v-if="vol.whatsapp_opt_in" class="pill pill--success text-xs">WA</span>
                <span class="check-mark">{{ inviteSelectedIds.has(vol.id) ? '✓' : '' }}</span>
              </div>
            </li>
          </ul>

          <p v-if="inviteError" class="error-text page-feedback">{{ inviteError }}</p>
        </div>

        <footer class="modal-foot">
          <span class="muted text-sm">{{ inviteSelectedIds.size }} selezionati</span>
          <div class="foot-actions">
            <button class="ghost-button" type="button" @click="closeInvite">Annulla</button>
            <button
              class="primary-button"
              type="button"
              :disabled="inviteSelectedIds.size === 0 || isSendingInvitations"
              @click="sendInvitations"
            >
              {{ isSendingInvitations ? 'Invio…' : `Invia ${inviteSelectedIds.size || ''} invito/i` }}
            </button>
          </div>
        </footer>
      </section>
    </div>
  </StaffShell>
</template>
