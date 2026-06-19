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

// ── Message composer ──────────────────────────────────────────────────────────

const DEFAULT_TEMPLATE = `Ciao {nome}! 👋

Ti scriviamo da LILT per invitarti a partecipare come volontario a:

📍 {titolo}
📅 {data}
🕐 {orario}
📌 {luogo}

Hai disponibilità? Clicca qui per confermare la tua partecipazione:
{link}

Grazie mille! 🙏
— Staff LILT`

const messageTemplate = ref(DEFAULT_TEMPLATE)
const previewVolunteerId = ref<string | null>(null)

const previewVolunteer = () => {
  const id = previewVolunteerId.value
  if (id) return volunteers.value.find((v) => v.id === id) ?? null
  // fall back to first selected, then first available
  const firstSelected = [...selectedVolunteerIds.value][0]
  if (firstSelected) return volunteers.value.find((v) => v.id === firstSelected) ?? null
  return uninvitedVolunteers()[0] ?? null
}

const buildMessage = (vol: { full_name: string }, responseUrl: string) => {
  if (!event.value) return messageTemplate.value
  const date = new Date(event.value.starts_at).toLocaleDateString('it-IT', {
    weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
  })
  const startTime = new Date(event.value.starts_at).toLocaleTimeString('it-IT', { hour: '2-digit', minute: '2-digit' })
  const endTime = new Date(event.value.ends_at).toLocaleTimeString('it-IT', { hour: '2-digit', minute: '2-digit' })
  return messageTemplate.value
    .replace(/{nome}/g, vol.full_name.split(' ')[0])
    .replace(/{titolo}/g, event.value.title)
    .replace(/{data}/g, date)
    .replace(/{orario}/g, `${startTime} – ${endTime}`)
    .replace(/{luogo}/g, event.value.location)
    .replace(/{link}/g, responseUrl)
}

const previewMessage = () => {
  const vol = previewVolunteer()
  if (!vol) return messageTemplate.value
  return buildMessage(vol, `https://tuosito.it/r/PREVIEW_TOKEN`)
}

const resetTemplate = () => {
  messageTemplate.value = DEFAULT_TEMPLATE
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

// ── Custom message to invited volunteers ─────────────────────────────────────

const customMsgSelectedIds = ref<Set<string>>(new Set())
const customMsgText = ref('')
const customMsgPreviewId = ref<string | null>(null)
const customMsgCopied = ref(false)

const invitedVolunteers = () =>
  invitations.value.map((inv) => volunteers.value.find((v) => v.id === inv.volunteer_id)).filter(Boolean) as typeof volunteers.value

const toggleCustomMsg = (id: string) => {
  if (customMsgSelectedIds.value.has(id)) {
    customMsgSelectedIds.value.delete(id)
  } else {
    customMsgSelectedIds.value.add(id)
  }
}

const customMsgPreviewVolunteer = () => {
  if (customMsgPreviewId.value) return volunteers.value.find((v) => v.id === customMsgPreviewId.value) ?? null
  const first = [...customMsgSelectedIds.value][0]
  if (first) return volunteers.value.find((v) => v.id === first) ?? null
  return invitedVolunteers()[0] ?? null
}

const customMsgRendered = () => {
  const vol = customMsgPreviewVolunteer()
  if (!vol || !customMsgText.value) return customMsgText.value
  return customMsgText.value
    .replace(/{nome}/g, vol.full_name.split(' ')[0])
    .replace(/{cognome}/g, vol.full_name.split(' ').slice(1).join(' '))
    .replace(/{titolo}/g, event.value?.title ?? '')
    .replace(/{luogo}/g, event.value?.location ?? '')
}

const copyCustomMsg = async () => {
  const vol = customMsgPreviewVolunteer()
  if (!vol) return
  const text = customMsgRendered()
  await navigator.clipboard.writeText(text)
  customMsgCopied.value = true
  setTimeout(() => { customMsgCopied.value = false }, 2000)
}

const selectAllInvited = () => {
  invitedVolunteers().forEach((v) => customMsgSelectedIds.value.add(v.id))
}

const clearCustomMsgSelection = () => {
  customMsgSelectedIds.value.clear()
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

      <!-- Custom message to invited volunteers -->
      <section class="list-card detail-card detail-card--full">
        <div class="section-header">
          <strong>Messaggio personalizzato</strong>
          <div style="display:flex;gap:0.5rem;align-items:center">
            <span v-if="customMsgSelectedIds.size > 0" class="pill">{{ customMsgSelectedIds.size }} destinatari</span>
            <button class="ghost-button" style="font-size:0.78rem;padding:0.25rem 0.6rem" type="button" @click="selectAllInvited">Seleziona tutti</button>
            <button v-if="customMsgSelectedIds.size > 0" class="ghost-button" style="font-size:0.78rem;padding:0.25rem 0.6rem" type="button" @click="clearCustomMsgSelection">Deseleziona</button>
          </div>
        </div>

        <div class="composer-grid" style="margin-top:1rem">
          <!-- Left: invited volunteer picker -->
          <div class="composer-volunteers">
            <p class="composer-label">Volontari invitati</p>
            <p v-if="invitedVolunteers().length === 0" class="muted" style="font-size:0.88rem;margin-top:0.5rem">
              Nessun volontario invitato ancora.
            </p>
            <ul v-else class="list">
              <li
                v-for="vol in invitedVolunteers()"
                :key="vol.id"
                class="volunteer-row"
                :class="{ selected: customMsgSelectedIds.has(vol.id) }"
                @click="toggleCustomMsg(vol.id); customMsgPreviewId = vol.id"
              >
                <div>
                  <strong>{{ vol.full_name }}</strong>
                  <p class="muted" style="font-size:0.82rem">{{ vol.phone_e164 }}</p>
                </div>
                <div style="display:flex;align-items:center;gap:0.5rem">
                  <span
                    :class="['pill', responseColors[invitations.find(i => i.volunteer_id === vol.id)?.response ?? 'pending']]"
                    style="font-size:0.7rem"
                  >
                    {{ responseLabelMap[invitations.find(i => i.volunteer_id === vol.id)?.response ?? 'pending'] }}
                  </span>
                  <span class="check-mark">{{ customMsgSelectedIds.has(vol.id) ? '✓' : '' }}</span>
                </div>
              </li>
            </ul>
          </div>

          <!-- Middle: message editor -->
          <div class="composer-editor">
            <p class="composer-label" style="margin-bottom:0.5rem">Messaggio</p>
            <textarea
              v-model="customMsgText"
              class="message-editor"
              rows="14"
              placeholder="Scrivi qui il tuo messaggio personalizzato…&#10;&#10;Usa {nome}, {cognome}, {titolo}, {luogo} per personalizzarlo."
            />
            <p class="composer-hint">
              Variabili: <code>{nome}</code> <code>{cognome}</code> <code>{titolo}</code> <code>{luogo}</code>
            </p>
          </div>

          <!-- Right: preview + copy -->
          <div class="composer-preview">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem">
              <p class="composer-label">Anteprima</p>
              <select
                v-if="invitedVolunteers().length"
                v-model="customMsgPreviewId"
                class="input-like"
                style="font-size:0.78rem;padding:0.2rem 0.5rem;border-radius:6px"
              >
                <option :value="null">— primo selezionato —</option>
                <option v-for="vol in invitedVolunteers()" :key="vol.id" :value="vol.id">
                  {{ vol.full_name }}
                </option>
              </select>
            </div>
            <div class="wa-bubble-wrap">
              <div class="wa-bubble">
                <pre class="wa-text">{{ customMsgRendered() || 'Il messaggio apparirà qui…' }}</pre>
              </div>
            </div>

            <div style="margin-top:0.85rem;display:flex;gap:0.5rem;flex-wrap:wrap">
              <button
                class="primary-button"
                type="button"
                :disabled="!customMsgText || customMsgSelectedIds.size === 0"
                @click="copyCustomMsg"
              >
                {{ customMsgCopied ? '✓ Copiato!' : '📋 Copia testo' }}
              </button>
              <p class="muted" style="font-size:0.78rem;align-self:center">
                Seleziona un volontario per copiare il messaggio personalizzato
              </p>
            </div>
          </div>
        </div>
      </section>

      <!-- Invite volunteers + message composer -->
      <section class="list-card detail-card detail-card--full">
        <div class="section-header">
          <strong>Componi messaggio di invito</strong>
          <span v-if="selectedVolunteerIds.size > 0" class="pill">{{ selectedVolunteerIds.size }} selezionati</span>
        </div>

        <div class="composer-grid">
          <!-- Left: volunteer picker -->
          <div class="composer-volunteers">
            <p class="composer-label">Seleziona volontari</p>
            <p v-if="isLoadingVolunteers" class="muted" style="font-size:0.88rem">Caricamento…</p>
            <ul v-else-if="uninvitedVolunteers().length" class="list">
              <li
                v-for="vol in uninvitedVolunteers()"
                :key="vol.id"
                class="volunteer-row"
                :class="{ selected: selectedVolunteerIds.has(vol.id) }"
                @click="toggleVolunteer(vol.id); previewVolunteerId = vol.id"
              >
                <div>
                  <strong>{{ vol.full_name }}</strong>
                  <p class="muted" style="font-size:0.82rem">{{ vol.phone_e164 }}</p>
                </div>
                <div style="display:flex;align-items:center;gap:0.5rem">
                  <span v-if="vol.whatsapp_opt_in" class="pill pill--success" style="font-size:0.7rem">WA</span>
                  <span class="check-mark">{{ selectedVolunteerIds.has(vol.id) ? '✓' : '' }}</span>
                </div>
              </li>
            </ul>
            <p v-else-if="!isLoadingVolunteers" class="muted" style="font-size:0.88rem;margin-top:0.75rem">
              Tutti i volontari sono già stati invitati.
            </p>
          </div>

          <!-- Middle: template editor -->
          <div class="composer-editor">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem">
              <p class="composer-label">Modello messaggio</p>
              <button class="ghost-button" style="font-size:0.78rem;padding:0.25rem 0.6rem" type="button" @click="resetTemplate">↺ Ripristina</button>
            </div>
            <textarea v-model="messageTemplate" class="message-editor" rows="14" />
            <p class="composer-hint">
              Variabili: <code>{nome}</code> <code>{titolo}</code> <code>{data}</code> <code>{orario}</code> <code>{luogo}</code> <code>{link}</code>
            </p>
          </div>

          <!-- Right: live preview -->
          <div class="composer-preview">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem">
              <p class="composer-label">Anteprima WhatsApp</p>
              <select
                v-if="uninvitedVolunteers().length"
                v-model="previewVolunteerId"
                class="input-like"
                style="font-size:0.78rem;padding:0.2rem 0.5rem;border-radius:6px"
              >
                <option :value="null">— primo disponibile —</option>
                <option v-for="vol in uninvitedVolunteers()" :key="vol.id" :value="vol.id">
                  {{ vol.full_name }}
                </option>
              </select>
            </div>
            <div class="wa-bubble-wrap">
              <div class="wa-bubble">
                <pre class="wa-text">{{ previewMessage() }}</pre>
              </div>
            </div>
          </div>
        </div>

        <p v-if="inviteSuccess" class="pill page-feedback" style="margin-top:0.85rem">{{ inviteSuccess }}</p>
        <p v-if="inviteError" class="error-text page-feedback" style="margin-top:0.85rem">{{ inviteError }}</p>

        <div style="margin-top:1rem;display:flex;gap:0.75rem;align-items:center">
          <button
            class="primary-button"
            type="button"
            :disabled="selectedVolunteerIds.size === 0 || isSendingInvitations"
            @click="sendInvitations"
          >
            {{ isSendingInvitations ? 'Invio in corso…' : `Invia ${selectedVolunteerIds.size || ''} invito/i` }}
          </button>
          <span v-if="selectedVolunteerIds.size === 0" class="muted" style="font-size:0.82rem">Seleziona almeno un volontario</span>
        </div>
      </section>
    </div>
  </StaffShell>
</template>
