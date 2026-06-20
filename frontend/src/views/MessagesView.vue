<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, reactive, ref } from 'vue'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'

type TestMessageRecord = {
  id: string
  recipients: string[]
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

type WhatsAppMessagesResponse = {
  messages: WhatsAppMessageResponse[]
}

type WhatsAppRecipient = {
  id: string
  name: string
  phone: string
}

type RecentMessageRecord = {
  recipients: string[]
  recipient_name: string
  status: string
}

type Volunteer = {
  id: string
  full_name: string
  phone_e164: string
  email: string | null
}

type EmailSendResult = {
  sent: boolean
  accepted: string[]
  error: string | null
}

type EventSummary = {
  id: string
  title: string
  location: string
  starts_at: string
}

type InvitationRead = {
  id: string
  volunteer_id: string
  response: 'pending' | 'accepted' | 'declined'
}

const form = reactive({
  recipient_type: 'volunteer',
  selected_recipient_id: '',
  phone: '',
  recipient_name: '',
  subject: 'Comunicazione LILT',
  message: 'Ciao! Questo e un messaggio WhatsApp di prova inviato dalla dashboard staff LILT.',
})

const isSubmitting = ref(false)
const isSendingEmail = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const messages = ref<TestMessageRecord[]>([])
const volunteers = ref<Volunteer[]>([])
const events = ref<EventSummary[]>([])
const eventInvitations = ref<InvitationRead[]>([])
const isLoadingEventVolunteers = ref(false)

const selectedEventVolunteers = computed(() =>
  eventInvitations.value
    .map((invitation) => volunteers.value.find((volunteer) => volunteer.id === invitation.volunteer_id))
    .filter((volunteer): volunteer is Volunteer => Boolean(volunteer)),
)

const selectedEmails = computed(() => {
  if (form.recipient_type === 'event') {
    return selectedEventVolunteers.value
      .map((volunteer) => volunteer.email)
      .filter((email): email is string => Boolean(email))
  }

  const volunteer = volunteers.value.find((item) => item.id === form.selected_recipient_id)
  return volunteer?.email ? [volunteer.email] : []
})

const formatRecentRecipients = (recipients: string[]) => recipients.join(', ')

const formatRecipient = (recipient: WhatsAppRecipient) => `${recipient.name} (${recipient.phone})`

const formatDateTime = (value: string) =>
  new Date(value).toLocaleString('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

const selectVolunteer = (volunteerId: string) => {
  const volunteer = volunteers.value.find((item) => item.id === volunteerId)

  if (!volunteer) {
    return
  }

  eventInvitations.value = []
  form.phone = volunteer.phone_e164
  form.recipient_name = volunteer.full_name
  form.selected_recipient_id = volunteer.id
}

const loadEventVolunteers = async (eventId: string) => {
  isLoadingEventVolunteers.value = true
  eventInvitations.value = []

  try {
    const response = await client.get<InvitationRead[]>(`/events/${eventId}/invitations`)
    eventInvitations.value = response.data
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Impossibile caricare i volontari associati all\'evento'
    } else {
      errorMessage.value = 'Impossibile caricare i volontari associati all\'evento'
    }
  } finally {
    isLoadingEventVolunteers.value = false
  }
}

const selectEvent = (eventId: string) => {
  const selectedEvent = events.value.find((item) => item.id === eventId)

  if (!selectedEvent) {
    return
  }

  form.phone = ''
  form.recipient_name = selectedEvent.title
  form.selected_recipient_id = selectedEvent.id
  void loadEventVolunteers(selectedEvent.id)
}

const selectFirstRecipient = () => {
  if (form.recipient_type === 'event') {
    if (events.value.length > 0) {
      selectEvent(events.value[0].id)
    }
    return
  }

  if (volunteers.value.length > 0) {
    selectVolunteer(volunteers.value[0].id)
  }
}

const handleRecipientTypeChange = () => {
  eventInvitations.value = []
  form.selected_recipient_id = ''
  form.phone = ''
  form.recipient_name = ''
  selectFirstRecipient()
}

const loadVolunteers = async () => {
  try {
    const response = await client.get<Volunteer[]>('/volunteers')
    volunteers.value = response.data

    if (form.recipient_type === 'volunteer' && volunteers.value.length > 0 && !form.phone) {
      selectFirstRecipient()
    }
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Impossibile caricare i volontari'
    } else {
      errorMessage.value = 'Impossibile caricare i volontari'
    }
  }
}

const loadEvents = async () => {
  try {
    const response = await client.get<EventSummary[]>('/events')
    events.value = response.data

    if (form.recipient_type === 'event' && events.value.length > 0 && !form.selected_recipient_id) {
      selectFirstRecipient()
    }
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Impossibile caricare gli eventi'
    } else {
      errorMessage.value = 'Impossibile caricare gli eventi'
    }
  }
}

const submit = async () => {
  isSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const recipients: WhatsAppRecipient[] = form.recipient_type === 'event'
      ? selectedEventVolunteers.value.map((volunteer) => ({
        id: volunteer.id,
        name: volunteer.full_name,
        phone: volunteer.phone_e164,
      }))
      : [{
        id: form.selected_recipient_id,
        name: form.recipient_name || 'Destinatario test',
        phone: form.phone,
      }]

    if (recipients.length === 0 || recipients.some((recipient) => !recipient.id || !recipient.name || !recipient.phone)) {
      errorMessage.value = form.recipient_type === 'event'
        ? 'Nessun volontario associato a questo evento'
        : 'Seleziona un destinatario'
      return
    }

    const response = await client.post<WhatsAppMessagesResponse>(
      '/whatsapp/messages',
      {
        event_id: form.recipient_type === 'event' ? form.selected_recipient_id : null,
        event_name: form.recipient_type === 'event' ? form.recipient_name : null,
        kind: 'custom',
        message: form.message,
        recipients: recipients.map((recipient) => ({
          to: recipient.phone,
          volunteer_id: recipient.id,
          recipient_name: recipient.name,
        })),
      },
    )
    const recentMessage: RecentMessageRecord = form.recipient_type === 'event'
      ? {
        recipients: recipients.map(formatRecipient),
        recipient_name: form.recipient_name || 'Evento test',
        status: response.data.messages.every((message) => message.received) ? 'received' : 'failed',
      }
      : {
        recipients: [formatRecipient({
          ...recipients[0],
          phone: response.data.messages[0]?.meta_request.payload.to ?? recipients[0].phone,
        })],
        recipient_name: recipients[0].name,
        status: response.data.messages[0]?.received ? 'received' : 'failed',
      }

    messages.value = [{
      id: `msg-${Date.now()}`,
      recipients: recentMessage.recipients,
      recipient_name: recentMessage.recipient_name,
      message: form.message,
      status: recentMessage.status,
      sent_at: new Date().toISOString(),
    }, ...messages.value]
    successMessage.value = recipients.length === 1 ? 'Messaggio inviato con successo' : 'Messaggi inviati con successo'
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

const sendEmail = async () => {
  isSendingEmail.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const recipients = selectedEmails.value

    if (recipients.length === 0) {
      errorMessage.value = form.recipient_type === 'event'
        ? 'Nessun volontario con email associato a questo evento'
        : 'Il destinatario selezionato non ha un indirizzo email'
      return
    }

    const response = await client.post<EmailSendResult>('/email/send', {
      to: recipients,
      subject: form.subject,
      body: form.message,
    })

    messages.value = [{
      id: `email-${Date.now()}`,
      recipients,
      recipient_name: form.recipient_name || 'Email',
      message: form.message,
      status: response.data.sent ? 'email inviata' : 'email fallita',
      sent_at: new Date().toISOString(),
    }, ...messages.value]

    if (response.data.sent) {
      successMessage.value = recipients.length === 1 ? 'Email inviata con successo' : 'Email inviate con successo'
    } else {
      errorMessage.value = response.data.error ?? "Errore nell'invio dell'email"
    }
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? "Errore nell'invio dell'email"
    } else {
      errorMessage.value = "Errore nell'invio dell'email"
    }
  } finally {
    isSendingEmail.value = false
  }
}

onMounted(() => {
  void loadVolunteers()
  void loadEvents()
})
</script>

<template>
  <StaffShell
    title="Comunicazioni WhatsApp e Email"
    subtitle="Testa l'invio di un messaggio personalizzato verso un numero volontario in mock locale."
  >
    <div class="two-column">
      <section class="list-card">
        <form class="auth-form" @submit.prevent="submit">
          <label class="field">
            <span>Tipo destinatario</span>
            <select v-model="form.recipient_type" @change="handleRecipientTypeChange">
              <option value="volunteer">Volontario</option>
              <option value="event">Evento</option>
            </select>
          </label>

          <label class="field">
            <span>Destinatario</span>
            <select
              v-if="form.recipient_type === 'volunteer'"
              v-model="form.selected_recipient_id"
              @change="selectVolunteer(($event.target as HTMLSelectElement).value)"
            >
              <option v-for="volunteer in volunteers" :key="volunteer.id" :value="volunteer.id">
                {{ volunteer.full_name }} - {{ volunteer.phone_e164 }}
              </option>
            </select>
            <select
              v-else
              v-model="form.selected_recipient_id"
              @change="selectEvent(($event.target as HTMLSelectElement).value)"
            >
              <option v-for="event in events" :key="event.id" :value="event.id">
                {{ event.title }} - {{ event.location }}
              </option>
            </select>
          </label>

          <div v-if="form.recipient_type === 'event'" class="event-recipient-list">
            <span>Volontari associati</span>
            <p v-if="isLoadingEventVolunteers" class="muted text-sm">Caricamento volontari...</p>
            <ul v-else-if="selectedEventVolunteers.length > 0">
              <li v-for="volunteer in selectedEventVolunteers" :key="volunteer.id">
                <strong>{{ volunteer.full_name }}</strong>
                <p class="muted text-sm">{{ volunteer.phone_e164 }}</p>
              </li>
            </ul>
            <p v-else class="muted text-sm">Nessun volontario associato a questo evento.</p>
          </div>

          <label class="field">
            <span>Oggetto email</span>
            <input v-model="form.subject" type="text" placeholder="Oggetto dell'email" />
          </label>

          <label class="field">
            <span>Testo del messaggio</span>
            <textarea v-model="form.message" placeholder="Scrivi il testo del messaggio" required />
          </label>

          <p class="muted">Usa questo pannello per simulare messaggi liberi prima dell'integrazione reale con WhatsApp.</p>
          <p v-if="successMessage" class="pill">{{ successMessage }}</p>
          <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>

          <div class="button-row">
            <button class="primary-button" type="submit" :disabled="isSubmitting || isSendingEmail">
              {{ isSubmitting ? 'Invio in corso...' : 'Invia messaggio WhatsApp' }}
            </button>
            <button
              class="secondary-button"
              type="button"
              :disabled="isSubmitting || isSendingEmail"
              @click="sendEmail"
            >
              {{ isSendingEmail ? 'Invio email...' : 'Invia email' }}
            </button>
          </div>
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
              <p class="muted">{{ formatRecentRecipients(message.recipients) }}</p>
              <p>{{ message.message }}</p>
            </div>
            <div>
              <span class="pill">{{ message.status }}</span>
              <p class="muted">{{ formatDateTime(message.sent_at) }}</p>
            </div>
          </li>
        </ul>
      </section>
    </div>
  </StaffShell>
</template>

<style scoped>
.button-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.button-row > button {
  flex: 1 1 auto;
}
</style>