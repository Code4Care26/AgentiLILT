<script setup lang="ts">
import axios from 'axios'
import { onMounted, ref } from 'vue'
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

const route = useRoute()
const router = useRouter()
const eventId = String(route.params.id)

const event = ref<EventRead | null>(null)
const invitations = ref<InvitationRead[]>([])
const volunteers = ref<Volunteer[]>([])
const selectedVolunteerIds = ref<Set<string>>(new Set())

const isLoadingEvent = ref(false)
const isLoadingInvitations = ref(false)
const isLoadingVolunteers = ref(false)
const isSendingInvitations = ref(false)

const eventError = ref('')
const inviteError = ref('')
const inviteSuccess = ref('')

const statusLabelMap: Record<string, string> = {
  draft: 'Bozza',
  open: 'Aperto',
  closed: 'Chiuso',
  completed: 'Completato',
}

const responseColors: Record<string, string> = {
  pending: '',
  accepted: 'pill--success',
  declined: 'pill--danger',
}

const responseLabelMap: Record<string, string> = {
  pending: 'In attesa',
  accepted: 'Confermato',
  declined: 'Rifiutato',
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

const invitedVolunteerIds = new Set<string>()

const uninvitedVolunteers = () =>
  volunteers.value.filter((v) => !invitedVolunteerIds.has(v.id))

const toggleVolunteer = (id: string) => {
  if (selectedVolunteerIds.value.has(id)) {
    selectedVolunteerIds.value.delete(id)
  } else {
    selectedVolunteerIds.value.add(id)
  }
}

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
    r.data.forEach((inv) => invitedVolunteerIds.add(inv.volunteer_id))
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

const sendInvitations = async () => {
  if (selectedVolunteerIds.value.size === 0) return
  isSendingInvitations.value = true
  inviteError.value = ''
  inviteSuccess.value = ''
  try {
    const r = await client.post<InvitationRead[]>(`/events/${eventId}/invitations`, {
      volunteer_ids: [...selectedVolunteerIds.value],
    })
    r.data.forEach((inv) => {
      invitations.value.unshift(inv)
      invitedVolunteerIds.add(inv.volunteer_id)
    })
    inviteSuccess.value = `${r.data.length} invito/i inviato/i con successo`
    selectedVolunteerIds.value.clear()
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

onMounted(async () => {
  await Promise.all([loadEvent(), loadInvitations(), loadVolunteers()])
})
</script>

<template>
  <StaffShell :title="event?.title ?? 'Dettaglio evento'" subtitle="Gestisci dettagli, inviti e risposte dei volontari.">
    <div class="page-toolbar">
      <button class="secondary-button" type="button" @click="router.push('/events')">
        ← Torna agli eventi
      </button>
      <span v-if="event" class="pill">{{ statusLabelMap[event.status] ?? event.status }}</span>
    </div>

    <p v-if="eventError" class="error-text page-feedback">{{ eventError }}</p>

    <!-- Event info -->
    <div v-if="event" class="detail-grid">
      <section class="list-card detail-card">
        <div class="section-header">
          <strong>Dettagli evento</strong>
        </div>
        <dl class="detail-list">
          <div class="detail-row">
            <dt>Data</dt>
            <dd>{{ formatDate(event.starts_at) }}</dd>
          </div>
          <div class="detail-row">
            <dt>Orario</dt>
            <dd>{{ formatTime(event.starts_at) }} – {{ formatTime(event.ends_at) }}</dd>
          </div>
          <div class="detail-row">
            <dt>Luogo</dt>
            <dd>{{ event.location }}</dd>
          </div>
          <div class="detail-row">
            <dt>Posti richiesti</dt>
            <dd>{{ event.slots_needed }}</dd>
          </div>
          <div v-if="event.description" class="detail-row">
            <dt>Note</dt>
            <dd class="muted">{{ event.description }}</dd>
          </div>
          <div class="detail-row">
            <dt>Creato il</dt>
            <dd class="muted">{{ formatDateTime(event.created_at) }}</dd>
          </div>
        </dl>
      </section>

      <!-- Invitations -->
      <section class="list-card detail-card">
        <div class="section-header">
          <strong>Inviti ({{ invitations.length }})</strong>
          <span v-if="isLoadingInvitations" class="muted" style="font-size:0.8rem">Caricamento…</span>
        </div>

        <ul v-if="invitations.length" class="list">
          <li v-for="inv in invitations" :key="inv.id">
            <div>
              <strong>{{ volunteers.find(v => v.id === inv.volunteer_id)?.full_name ?? inv.volunteer_id.slice(0, 8) }}</strong>
              <p v-if="inv.note" class="muted" style="font-size:0.82rem">{{ inv.note }}</p>
              <p v-if="inv.responded_at" class="muted" style="font-size:0.78rem">
                Risposto: {{ formatDateTime(inv.responded_at) }}
              </p>
            </div>
            <div>
              <span :class="['pill', responseColors[inv.response]]">
                {{ responseLabelMap[inv.response] ?? inv.response }}
              </span>
              <p style="margin-top:0.35rem">
                <a :href="inv.response_url" target="_blank" class="link-small">Apri link →</a>
              </p>
            </div>
          </li>
        </ul>

        <p v-else-if="!isLoadingInvitations" class="muted" style="margin-top:0.85rem;font-size:0.88rem">
          Nessun invito inviato ancora.
        </p>
      </section>

      <!-- Invite volunteers -->
      <section class="list-card detail-card detail-card--full">
        <div class="section-header">
          <strong>Invita volontari</strong>
          <span v-if="selectedVolunteerIds.size > 0" class="pill">{{ selectedVolunteerIds.size }} selezionati</span>
        </div>

        <p v-if="isLoadingVolunteers" class="muted" style="margin-top:0.85rem;font-size:0.88rem">Caricamento volontari…</p>

        <ul v-else-if="uninvitedVolunteers().length" class="list">
          <li
            v-for="vol in uninvitedVolunteers()"
            :key="vol.id"
            class="volunteer-row"
            :class="{ selected: selectedVolunteerIds.has(vol.id) }"
            @click="toggleVolunteer(vol.id)"
          >
            <div>
              <strong>{{ vol.full_name }}</strong>
              <p class="muted">{{ vol.phone_e164 }}</p>
            </div>
            <div style="display:flex;align-items:center;gap:0.5rem">
              <span v-if="vol.whatsapp_opt_in" class="pill pill--success" style="font-size:0.7rem">WhatsApp</span>
              <span class="check-mark">{{ selectedVolunteerIds.has(vol.id) ? '✓' : '' }}</span>
            </div>
          </li>
        </ul>

        <p v-else-if="!isLoadingVolunteers" class="muted" style="margin-top:0.85rem;font-size:0.88rem">
          Tutti i volontari sono già stati invitati.
        </p>

        <p v-if="inviteSuccess" class="pill page-feedback" style="margin-top:0.85rem">{{ inviteSuccess }}</p>
        <p v-if="inviteError" class="error-text page-feedback" style="margin-top:0.85rem">{{ inviteError }}</p>

        <div style="margin-top:1rem">
          <button
            class="primary-button"
            type="button"
            :disabled="selectedVolunteerIds.size === 0 || isSendingInvitations"
            @click="sendInvitations"
          >
            {{ isSendingInvitations ? 'Invio in corso…' : 'Invia inviti' }}
          </button>
        </div>
      </section>
    </div>
  </StaffShell>
</template>
