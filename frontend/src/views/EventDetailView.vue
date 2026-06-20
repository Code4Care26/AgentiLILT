<script setup lang="ts">
import axios from 'axios'
import confetti from 'canvas-confetti'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import client from '../api/client'
import { fetchLocationPhoto, isUnsplashEnabled, type LocationPhoto } from '../api/unsplash'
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

type InvitationResponse = InvitationRead['response']
type EditableInvitationResponse = Extract<InvitationResponse, 'accepted' | 'declined'>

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

type MessageLog = {
  id: string
  recipient_id: string | null
  recipient_type: string
  to_phone: string[] | null
  recipient_name: string | null
  body: string
  kind: string
  status: string
  created_at: string
}

type WhatsAppMessageResponse = {
  received: boolean
}

type WhatsAppMessagesResponse = {
  messages: WhatsAppMessageResponse[]
}

type EmailSendResult = {
  sent: boolean
  accepted: string[]
  error: string | null
}

const route = useRoute()
const router = useRouter()
const eventId = String(route.params.id)

const event = ref<EventRead | null>(null)
const invitations = ref<InvitationRead[]>([])
const volunteers = ref<Volunteer[]>([])
const finalVolunteerIds = ref<Set<string>>(new Set())
const messages = ref<MessageLog[]>([])

const isLoadingEvent = ref(false)
const isLoadingInvitations = ref(false)
const isLoadingVolunteers = ref(false)
const isStaffing = ref(false)
const isOpeningEvent = ref(false)
const updatingInvitationId = ref<string | null>(null)
const openInvitationMenuId = ref<string | null>(null)

const eventError = ref('')
const tableError = ref('')
const tableSuccess = ref('')
const locationPhoto = ref<LocationPhoto | null>(null)
const isEditModalOpen = ref(false)
const isSavingEvent = ref(false)

const editForm = reactive({
  title: '',
  type: 'altro',
  location: '',
  date: '',
  start_time: '09:00',
  end_time: '13:00',
  slots_needed: 1,
  notes: '',
})

const statusLabelMap: Record<string, string> = {
  draft: 'Bozza',
  open: 'Aperto',
  closed: 'Chiuso',
  completed: 'Completato',
}

const stateMeta: Record<VolunteerState, { label: string; pill: string }> = {
  invited: { label: 'Invitato', pill: '' },
  available: { label: 'Disponibile', pill: 'pill--available' },
  unavailable: { label: 'Non disponibile', pill: 'pill--danger' },
  staffed: { label: 'In staff', pill: 'pill--staffed' },
}

const invitationStatusOptions: { response: EditableInvitationResponse; label: string }[] = [
  { response: 'accepted', label: 'Disponibile' },
  { response: 'declined', label: 'Non disponibile' },
]

const pluralize = (count: number, singular: string, plural: string) => (count === 1 ? singular : plural)

const formatCount = (count: number, singular: string, plural: string) =>
  `${count} ${pluralize(count, singular, plural)}`

const formatDate = (value: string) =>
  new Date(value).toLocaleDateString('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })

const formatTime = (value: string) =>
  new Date(value).toLocaleTimeString('it-IT', { hour: '2-digit', minute: '2-digit', hour12: false })

const formatDateTime = (value: string) =>
  new Date(value).toLocaleString('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

const toInputDate = (value: string) => {
  const date = new Date(value)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const toInputTime = (value: string) => {
  const date = new Date(value)
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  return `${hours}:${minutes}`
}

const typeLabelMap: Record<string, string> = {
  tour_prevenzione: 'Tour prevenzione',
  raccolta_fondi: 'Raccolta fondi',
  altro: 'Altro',
}

const eventType = computed(() => {
  const [type] = event.value?.description?.split('\n', 1) ?? []
  return type && typeLabelMap[type] ? type : 'altro'
})

const showHero = computed(() => Boolean(event.value && isUnsplashEnabled()))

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

const canOpenEvent = computed(() =>
  event.value?.status === 'draft'
  && counts.value.staffed === event.value.slots_needed,
)

const canEditEvent = computed(() => event.value?.status === 'draft')

const staffNudge = computed(() => {
  if (rows.value.length === 0) return ''
  if (counts.value.staffed > 0) return ''
  if (counts.value.available > 0) {
    const volunteerText = formatCount(counts.value.available, 'volontario disponibile', 'volontari disponibili')
    return `Hai ${volunteerText}. Selezionali e premi “Metti in staff” per poterli contattare.`
  }
  return 'Nessun volontario disponibile per ora. Attendi le risposte agli inviti prima di comporre lo staff.'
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
  if (ok) {
    tableSuccess.value = 'Volontari aggiunti allo staff.'
    triggerConfetti()
  }
}

const unstaffSelected = async () => {
  if (!canUnstaffSelection.value) return
  const removeIds = new Set(selectedRows.value.map((r) => r.volunteer.id))
  const target = [...finalVolunteerIds.value].filter((id) => !removeIds.has(id))
  const ok = await persistStaff(target)
  if (ok) tableSuccess.value = 'Volontari rimossi dallo staff.'
}

const openEvent = async () => {
  if (!event.value || !canOpenEvent.value || isOpeningEvent.value) return
  const confirmed = window.confirm('Aprire questo evento? Dopo la conferma lo stato diventera Aperto.')
  if (!confirmed) return

  isOpeningEvent.value = true
  eventError.value = ''
  tableSuccess.value = ''
  try {
    const result = await client.patch<EventRead>(`/events/${eventId}/status`, { status: 'open' })
    event.value = result.data
    tableSuccess.value = 'Evento aperto.'
  } catch (error) {
    if (axios.isAxiosError(error)) {
      eventError.value = error.response?.data?.detail ?? 'Impossibile aprire l\'evento'
    } else {
      eventError.value = 'Impossibile aprire l\'evento'
    }
  } finally {
    isOpeningEvent.value = false
  }
}

const openEditEvent = () => {
  if (!event.value || !canEditEvent.value) return
  tableSuccess.value = ''
  eventError.value = ''

  editForm.title = event.value.title
  editForm.type = eventType.value
  editForm.location = event.value.location
  editForm.date = toInputDate(event.value.starts_at)
  editForm.start_time = toInputTime(event.value.starts_at)
  editForm.end_time = toInputTime(event.value.ends_at)
  editForm.slots_needed = event.value.slots_needed
  editForm.notes = eventNotes.value

  isEditModalOpen.value = true
}

const closeEditEvent = () => {
  isEditModalOpen.value = false
}

const saveEventChanges = async () => {
  if (!event.value || !canEditEvent.value || isSavingEvent.value) return

  isSavingEvent.value = true
  eventError.value = ''
  tableSuccess.value = ''

  try {
    const response = await client.patch<EventRead>(`/events/${eventId}`, {
      title: editForm.title,
      description: [editForm.type, editForm.notes.trim()].filter(Boolean).join('\n') || null,
      location: editForm.location,
      starts_at: `${editForm.date}T${editForm.start_time}:00`,
      ends_at: `${editForm.date}T${editForm.end_time}:00`,
      slots_needed: editForm.slots_needed,
    })

    event.value = response.data
    void loadLocationPhoto(response.data.location)
    tableSuccess.value = 'Evento aggiornato con successo.'
    closeEditEvent()
  } catch (error) {
    if (axios.isAxiosError(error)) {
      eventError.value = error.response?.data?.detail ?? 'Impossibile aggiornare l evento'
    } else {
      eventError.value = 'Impossibile aggiornare l evento'
    }
  } finally {
    isSavingEvent.value = false
  }
}

const invitationStatusOptionsFor = (row: VolunteerRow) =>
  invitationStatusOptions.filter((option) => option.response !== row.invitation.response)

const toggleInvitationMenu = (invitationId: string) => {
  openInvitationMenuId.value = openInvitationMenuId.value === invitationId ? null : invitationId
}

const closeInvitationMenu = () => {
  openInvitationMenuId.value = null
}

const updateInvitationStatus = async (row: VolunteerRow, response: EditableInvitationResponse) => {
  if (row.invitation.response === response || updatingInvitationId.value) return

  updatingInvitationId.value = row.invitation.id
  tableError.value = ''
  tableSuccess.value = ''

  try {
    const result = await client.patch<InvitationRead>(`/events/${eventId}/invitations/${row.invitation.id}`, {
      response,
    })
    invitations.value = invitations.value.map((invitation) => (
      invitation.id === row.invitation.id ? result.data : invitation
    ))

    if (response === 'declined') {
      const nextStaff = new Set(finalVolunteerIds.value)
      nextStaff.delete(row.volunteer.id)
      finalVolunteerIds.value = nextStaff
      const nextSelected = new Set(selectedIds.value)
      nextSelected.delete(row.volunteer.id)
      selectedIds.value = nextSelected
    }

    tableSuccess.value = response === 'accepted'
      ? 'Candidatura segnata come disponibile.'
      : 'Candidatura segnata come non disponibile.'
  } catch (error) {
    if (axios.isAxiosError(error)) {
      tableError.value = error.response?.data?.detail ?? 'Errore aggiornamento stato candidatura'
    } else {
      tableError.value = 'Errore aggiornamento stato candidatura'
    }
  } finally {
    updatingInvitationId.value = null
    closeInvitationMenu()
  }
}

const colors = ['#5e5ce6', '#3fa66a', '#d64545', '#ffb020', '#7c6df2', '#17a2b8', '#ff6bcb', '#00c2ff']

const fireConfettiCannon = (originX: number) => {
  confetti({
    particleCount: 90,
    angle: originX < 0.5 ? 60 : 120,
    spread: 70,
    startVelocity: 55,
    origin: { x: originX, y: 0.62 },
    colors,
    scalar: 0.95,
    ticks: 260,
    zIndex: 200,
    disableForReducedMotion: true,
  })
}

const triggerConfetti = () => {
  // Center burst.
  confetti({
    particleCount: 140,
    spread: 100,
    startVelocity: 45,
    origin: { x: 0.5, y: 0.5 },
    colors,
    scalar: 1,
    ticks: 280,
    zIndex: 200,
    disableForReducedMotion: true,
  })
  // Two angled side cannons for a fuller, realistic fall.
  fireConfettiCannon(0.2)
  fireConfettiCannon(0.8)
}

onBeforeUnmount(() => {
  window.removeEventListener('click', closeInvitationMenu)
  confetti.reset()
})

// ── Invite modal ───────────────────────────────────────────────────────────────

const isInviteOpen = ref(false)
const inviteSelectedIds = ref<Set<string>>(new Set())
const isSendingInvitations = ref(false)
const isSendingInviteEmails = ref(false)
const inviteError = ref('')
const inviteEmailSubject = ref('Invito volontari LILT')
const isManualAddOpen = ref(false)
const manualAddSelectedIds = ref<Set<string>>(new Set())
const manualAddStatus = ref<EditableInvitationResponse>('accepted')
const isAddingManualVolunteers = ref(false)
const manualAddError = ref('')

const DEFAULT_INVITE_TEMPLATE = `Ciao {nome}! 👋

Ti invitiamo come volontario LILT all'evento:

📍 {titolo}
📅 {data}
🕐 {orario}
📌 {luogo}

Conferma al responsabile dell'evento.

Grazie! — Staff LILT`

const inviteTemplate = ref(DEFAULT_INVITE_TEMPLATE)
const inviteEditor = ref<HTMLTextAreaElement | null>(null)
const staffEditor = ref<HTMLTextAreaElement | null>(null)

type Variable = { token: string; label: string; hint: string }

const INVITE_VARIABLES: Variable[] = [
  { token: '{nome}', label: 'Nome', hint: 'Nome del volontario' },
  { token: '{titolo}', label: 'Titolo evento', hint: 'Nome dell\'evento' },
  { token: '{data}', label: 'Data', hint: 'Data dell\'evento' },
  { token: '{orario}', label: 'Orario', hint: 'Orario di inizio e fine' },
  { token: '{luogo}', label: 'Luogo', hint: 'Sede dell\'evento' },
]

const STAFF_VARIABLES: Variable[] = [
  { token: '{nome}', label: 'Nome', hint: 'Nome del volontario' },
  { token: '{cognome}', label: 'Cognome', hint: 'Cognome del volontario' },
  { token: '{titolo}', label: 'Titolo evento', hint: 'Nome dell\'evento' },
  { token: '{data}', label: 'Data', hint: 'Data dell\'evento' },
  { token: '{orario}', label: 'Orario', hint: 'Orario di inizio e fine' },
  { token: '{luogo}', label: 'Luogo', hint: 'Sede dell\'evento' },
]

const insertVariable = (target: 'invite' | 'staff', token: string) => {
  const editorRef = target === 'invite' ? inviteEditor : staffEditor
  const model = target === 'invite' ? inviteTemplate : staffTemplate
  const el = editorRef.value
  const current = model.value
  if (!el) {
    model.value = current + token
    return
  }
  const start = el.selectionStart ?? current.length
  const end = el.selectionEnd ?? current.length
  model.value = current.slice(0, start) + token + current.slice(end)
  void nextTick(() => {
    el.focus()
    const caret = start + token.length
    el.setSelectionRange(caret, caret)
  })
}

const fillTemplate = (tpl: string, vol: Volunteer, link = '') => {
  if (!event.value) return tpl
  const date = formatDate(event.value.starts_at)
  const startTime = formatTime(event.value.starts_at)
  const endTime = formatTime(event.value.ends_at)
  return tpl
    .replace(/{nome}/g, vol.full_name.split(' ')[0])
    .replace(/{cognome}/g, vol.full_name.split(' ').slice(1).join(' '))
    .replace(/{titolo}/g, event.value.title)
    .replace(/{data}/g, date)
    .replace(/{orario}/g, `${startTime} – ${endTime}`)
    .replace(/{luogo}/g, event.value.location)
    .replace(/{link}/g, link || 'https://lilt.it/r/…')
}

const invitePreview = computed(() => {
  const first = [...inviteSelectedIds.value][0]
  const vol = first ? volunteerById(first) : uninvitedVolunteers.value[0]
  if (!vol) return inviteTemplate.value
  return fillTemplate(inviteTemplate.value, vol)
})

const resetInviteTemplate = () => {
  inviteTemplate.value = DEFAULT_INVITE_TEMPLATE
}

const inviteEmailRecipients = computed(() =>
  [...inviteSelectedIds.value]
    .map((id) => volunteerById(id))
    .filter((vol): vol is Volunteer & { email: string } => Boolean(vol?.email)),
)

const invitedVolunteerIds = computed(() => new Set(invitations.value.map((i) => i.volunteer_id)))

const uninvitedVolunteers = computed(() =>
  volunteers.value.filter((v) => !invitedVolunteerIds.value.has(v.id)),
)

const allUninvitedSelected = computed(() =>
  uninvitedVolunteers.value.length > 0
  && uninvitedVolunteers.value.every((vol) => inviteSelectedIds.value.has(vol.id)),
)

const allManualAddSelected = computed(() =>
  uninvitedVolunteers.value.length > 0
  && uninvitedVolunteers.value.every((vol) => manualAddSelectedIds.value.has(vol.id)),
)

const openInvite = () => {
  inviteSelectedIds.value = new Set()
  inviteEmailSubject.value = 'Invito volontari LILT'
  inviteError.value = ''
  isInviteOpen.value = true
}

const closeInvite = () => {
  isInviteOpen.value = false
}

const openManualAdd = () => {
  manualAddSelectedIds.value = new Set()
  manualAddStatus.value = 'accepted'
  manualAddError.value = ''
  isManualAddOpen.value = true
}

const closeManualAdd = () => {
  isManualAddOpen.value = false
}

const toggleInvite = (id: string) => {
  const next = new Set(inviteSelectedIds.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  inviteSelectedIds.value = next
}

const toggleManualAdd = (id: string) => {
  const next = new Set(manualAddSelectedIds.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  manualAddSelectedIds.value = next
}

const toggleSelectAllInvites = () => {
  if (allUninvitedSelected.value) {
    inviteSelectedIds.value = new Set()
    return
  }
  inviteSelectedIds.value = new Set(uninvitedVolunteers.value.map((vol) => vol.id))
}

const toggleSelectAllManualAdd = () => {
  if (allManualAddSelected.value) {
    manualAddSelectedIds.value = new Set()
    return
  }
  manualAddSelectedIds.value = new Set(uninvitedVolunteers.value.map((vol) => vol.id))
}

const addManualVolunteers = async () => {
  if (manualAddSelectedIds.value.size === 0 || isAddingManualVolunteers.value) return
  isAddingManualVolunteers.value = true
  manualAddError.value = ''
  tableSuccess.value = ''

  try {
    const createdResponse = await client.post<InvitationRead[]>(`/events/${eventId}/invitations`, {
      volunteer_ids: [...manualAddSelectedIds.value],
    })
    const updatedResponses = await Promise.all(createdResponse.data.map((invitation) =>
      client.patch<InvitationRead>(`/events/${eventId}/invitations/${invitation.id}`, {
        response: manualAddStatus.value,
      }),
    ))
    const updatedInvitations = updatedResponses.map((response) => response.data)
    const updatedIds = new Set(updatedInvitations.map((invitation) => invitation.id))
    invitations.value = [
      ...updatedInvitations,
      ...invitations.value.filter((invitation) => !updatedIds.has(invitation.id)),
    ]

    if (manualAddStatus.value === 'declined') {
      const declinedVolunteerIds = new Set(updatedInvitations.map((invitation) => invitation.volunteer_id))
      finalVolunteerIds.value = new Set([...finalVolunteerIds.value].filter((id) => !declinedVolunteerIds.has(id)))
    }

    const statusLabel = manualAddStatus.value === 'accepted' ? 'disponibili' : 'non disponibili'
    tableSuccess.value = `${formatCount(updatedInvitations.length, 'volontario aggiunto', 'volontari aggiunti')} come ${statusLabel}.`
    manualAddSelectedIds.value = new Set()
    closeManualAdd()
  } catch (error) {
    if (axios.isAxiosError(error)) {
      manualAddError.value = error.response?.data?.detail ?? 'Errore durante l\'aggiunta dei volontari'
    } else {
      manualAddError.value = 'Errore durante l\'aggiunta dei volontari'
    }
  } finally {
    isAddingManualVolunteers.value = false
  }
}

const inviteAllWithOneClick = async () => {
  if (isSendingInvitations.value || uninvitedVolunteers.value.length === 0) return
  inviteSelectedIds.value = new Set(uninvitedVolunteers.value.map((vol) => vol.id))
  await sendInvitations()
}

const sendInvitations = async () => {
  if (inviteSelectedIds.value.size === 0) return
  isSendingInvitations.value = true
  inviteError.value = ''
  tableSuccess.value = ''
  let invitationsCreated = false
  try {
    const r = await client.post<InvitationRead[]>(`/events/${eventId}/invitations`, {
      volunteer_ids: [...inviteSelectedIds.value],
    })
    invitationsCreated = true
    const existing = new Set(invitations.value.map((i) => i.id))
    r.data.forEach((inv) => {
      if (!existing.has(inv.id)) invitations.value.unshift(inv)
    })

    const invitationPayloads = r.data.flatMap((inv) => {
      const vol = volunteerById(inv.volunteer_id)
      if (!vol) return []
      return [{
        message: fillTemplate(inviteTemplate.value, vol, inv.response_url),
        recipient: {
          to: vol.phone_e164,
          volunteer_id: vol.id,
          recipient_name: vol.full_name,
        },
      }]
    })

    if (invitationPayloads.length === 0) {
      inviteError.value = 'Inviti creati, ma nessun numero WhatsApp valido trovato.'
      return
    }

    const responses = await Promise.all(invitationPayloads.map((payload) =>
      client.post<WhatsAppMessagesResponse>('/whatsapp/messages', {
        event_id: eventId,
        event_name: event.value?.title ?? null,
        kind: 'invitation',
        message: payload.message,
        recipients: [payload.recipient],
      }),
    ))
    const sent = responses.flatMap((response) => response.data.messages).filter((message) => message.received).length
    await loadMessages()

    if (sent === invitationPayloads.length) {
      const invitationText = formatCount(r.data.length, 'invito creato', 'inviti creati')
      const messageText = formatCount(sent, 'messaggio WhatsApp inviato', 'messaggi WhatsApp inviati')
      tableSuccess.value = `${invitationText} · ${messageText}.`
      closeInvite()
    } else {
      inviteError.value = `Inviti creati, ma WhatsApp ha inviato ${sent}/${invitationPayloads.length} ${pluralize(sent, 'messaggio', 'messaggi')}.`
    }
  } catch (error) {
    if (axios.isAxiosError(error)) {
      inviteError.value = invitationsCreated
        ? error.response?.data?.detail ?? 'Inviti creati, ma errore durante l\'invio WhatsApp'
        : error.response?.data?.detail ?? 'Errore nell\'invio degli inviti'
    } else {
      inviteError.value = invitationsCreated
        ? 'Inviti creati, ma errore durante l\'invio WhatsApp'
        : 'Errore nell\'invio degli inviti'
    }
  } finally {
    isSendingInvitations.value = false
  }
}

const sendInvitationsByEmail = async () => {
  if (inviteSelectedIds.value.size === 0) return

  isSendingInviteEmails.value = true
  inviteError.value = ''
  tableSuccess.value = ''
  let invitationsCreated = false

  try {
    const r = await client.post<InvitationRead[]>(`/events/${eventId}/invitations`, {
      volunteer_ids: [...inviteSelectedIds.value],
    })
    invitationsCreated = true

    const existing = new Set(invitations.value.map((i) => i.id))
    r.data.forEach((inv) => {
      if (!existing.has(inv.id)) invitations.value.unshift(inv)
    })

    const emailSubject = inviteEmailSubject.value.trim() || 'Invito volontari LILT'
    const emailPayloads = r.data.flatMap((inv) => {
      const vol = volunteerById(inv.volunteer_id)
      if (!vol?.email) return []
      return [{
        to: [vol.email],
        subject: emailSubject,
        body: fillTemplate(inviteTemplate.value, vol, inv.response_url),
      }]
    })

    if (emailPayloads.length === 0) {
      inviteError.value = 'Inviti creati, ma nessun indirizzo email valido trovato.'
      return
    }

    const responses = await Promise.all(emailPayloads.map((payload) =>
      client.post<EmailSendResult>('/email/send', payload),
    ))
    const sent = responses.filter((response) => response.data.sent).length

    if (sent === emailPayloads.length) {
      const invitationText = formatCount(r.data.length, 'invito creato', 'inviti creati')
      const emailText = formatCount(sent, 'email inviata', 'email inviate')
      tableSuccess.value = `${invitationText} · ${emailText}.`
      closeInvite()
    } else {
      inviteError.value = `Inviti creati, ma email inviate ${sent}/${emailPayloads.length}.`
    }
  } catch (error) {
    if (axios.isAxiosError(error)) {
      inviteError.value = invitationsCreated
        ? error.response?.data?.detail ?? 'Inviti creati, ma errore durante l\'invio email'
        : error.response?.data?.detail ?? 'Errore nell\'invio degli inviti'
    } else {
      inviteError.value = invitationsCreated
        ? 'Inviti creati, ma errore durante l\'invio email'
        : 'Errore nell\'invio degli inviti'
    }
  } finally {
    isSendingInviteEmails.value = false
  }
}

// ── Staff message composer ──────────────────────────────────────────────────────

const isMsgOpen = ref(false)
const isSendingMsg = ref(false)
const isSendingMsgEmail = ref(false)
const msgError = ref('')
const msgRecipientIds = ref<string[]>([])
const msgEmailSubject = ref('Comunicazione staff LILT')

const DEFAULT_STAFF_TEMPLATE = `Ciao {nome}! 👋

Aggiornamento operativo per l'evento:

📍 {titolo}
📅 {data}
🕐 {orario}
📌 {luogo}

— Staff LILT`

const staffTemplate = ref(DEFAULT_STAFF_TEMPLATE)

const staffedRows = computed(() => rows.value.filter((r) => r.state === 'staffed'))

const msgRecipients = computed(() =>
  msgRecipientIds.value
    .map((id) => volunteerById(id))
    .filter((v): v is Volunteer => v !== undefined),
)

const msgEmailRecipients = computed(() =>
  msgRecipients.value.filter((vol): vol is Volunteer & { email: string } => Boolean(vol.email)),
)

const openStaffMessage = (ids?: string[]) => {
  const target = ids && ids.length ? ids : staffedRows.value.map((r) => r.volunteer.id)
  msgRecipientIds.value = target
  staffTemplate.value = DEFAULT_STAFF_TEMPLATE
  msgEmailSubject.value = 'Comunicazione staff LILT'
  msgError.value = ''
  isMsgOpen.value = true
}

const closeStaffMessage = () => {
  isMsgOpen.value = false
}

const staffMsgPreview = computed(() => {
  const vol = msgRecipients.value[0]
  if (!vol) return staffTemplate.value
  return fillTemplate(staffTemplate.value, vol)
})

const resetStaffTemplate = () => {
  staffTemplate.value = DEFAULT_STAFF_TEMPLATE
}

const sendStaffMessage = async () => {
  if (msgRecipients.value.length === 0 || !staffTemplate.value.trim()) return
  isSendingMsg.value = true
  msgError.value = ''
  const staffMessagePayloads = msgRecipients.value.map((vol) => ({
    message: fillTemplate(staffTemplate.value, vol),
    recipient: {
      to: vol.phone_e164,
      volunteer_id: vol.id,
      recipient_name: vol.full_name,
    },
  }))
  let sent = 0
  try {
    const responses = await Promise.all(staffMessagePayloads.map((payload) =>
      client.post<WhatsAppMessagesResponse>('/whatsapp/messages', {
        event_id: eventId,
        event_name: event.value?.title ?? null,
        kind: 'staff',
        message: payload.message,
        recipients: [payload.recipient],
      }),
    ))
    sent = responses.flatMap((response) => response.data.messages).filter((message) => message.received).length
  } catch {
    sent = 0
  }
  isSendingMsg.value = false
  void loadMessages()
  if (sent === msgRecipients.value.length) {
    tableSuccess.value = `Messaggio inviato a ${formatCount(sent, 'volontario', 'volontari')}.`
    selectedIds.value = new Set()
    closeStaffMessage()
  } else {
    msgError.value = `Inviati ${sent}/${msgRecipients.value.length}. Riprova per i restanti.`
  }
}

const sendStaffEmail = async () => {
  if (msgEmailRecipients.value.length === 0 || !staffTemplate.value.trim()) {
    msgError.value = 'Nessun destinatario con email valido.'
    return
  }

  isSendingMsgEmail.value = true
  msgError.value = ''

  const emailSubject = msgEmailSubject.value.trim() || 'Comunicazione staff LILT'
  const emailPayloads = msgEmailRecipients.value.map((vol) => ({
    to: [vol.email],
    subject: emailSubject,
    body: fillTemplate(staffTemplate.value, vol),
  }))

  let sent = 0
  try {
    const responses = await Promise.all(emailPayloads.map((payload) =>
      client.post<EmailSendResult>('/email/send', payload),
    ))
    sent = responses.filter((response) => response.data.sent).length
  } catch {
    sent = 0
  }

  isSendingMsgEmail.value = false

  if (sent === emailPayloads.length) {
    tableSuccess.value = `Email inviata a ${formatCount(sent, 'volontario', 'volontari')}.`
    selectedIds.value = new Set()
    closeStaffMessage()
  } else {
    msgError.value = `Email inviate ${sent}/${emailPayloads.length}. Riprova per i restanti.`
  }
}

const canMessageSelection = computed(() =>
  selectedRows.value.length > 0 && selectedRows.value.every((r) => r.state === 'staffed'),
)

// ── Loaders ────────────────────────────────────────────────────────────────────

const loadEvent = async () => {
  isLoadingEvent.value = true
  eventError.value = ''
  try {
    const r = await client.get<EventRead>(`/events/${eventId}`)
    event.value = r.data
    void loadLocationPhoto(r.data.location)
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

const loadLocationPhoto = async (location: string) => {
  if (!isUnsplashEnabled()) return
  locationPhoto.value = await fetchLocationPhoto(location)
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

const loadMessages = async () => {
  try {
    const r = await client.get<MessageLog[]>(`/events/${eventId}/messages`)
    messages.value = r.data
  } catch {
    messages.value = []
  }
}

const kindLabelMap: Record<string, string> = {
  invitation: 'Invito',
  staff: 'Staff',
  custom: 'Messaggio',
}

const formatDateTimeFull = (value: string) =>
  new Date(value).toLocaleString('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

const formatPhoneList = (phones: string[] | null) => phones?.join(', ') ?? ''

onMounted(async () => {
  window.addEventListener('click', closeInvitationMenu)
  await Promise.all([
    loadEvent(),
    loadInvitations(),
    loadVolunteers(),
    loadFinalVolunteers(),
    loadMessages(),
  ])
})
</script>

<template>
  <StaffShell
    :title="event?.title ?? 'Dettaglio evento'"
    subtitle="Gestisci dettagli, inviti e staff dei volontari."
    :hide-intro="showHero"
  >
    <!-- Hero banner with title overlay -->
    <div
      v-if="showHero"
      class="event-banner event-banner--hero"
      :class="{ 'event-banner--photo': locationPhoto }"
      :style="locationPhoto ? { backgroundImage: `url(${locationPhoto.url})` } : undefined"
    >
      <div class="event-banner-top">
        <button class="banner-button" type="button" @click="router.push('/events')">
          ← Torna agli eventi
        </button>
        <div v-if="event" class="event-status-actions">
          <span class="pill pill--onhero">{{ statusLabelMap[event.status] ?? event.status }}</span>
          <button
            v-if="canEditEvent"
            class="edit-event-button edit-event-button--onhero"
            type="button"
            :disabled="isSavingEvent"
            @click="openEditEvent"
          >
            Modifica
          </button>
          <button
            v-if="canOpenEvent"
            class="open-event-button open-event-button--onhero"
            type="button"
            :disabled="isOpeningEvent"
            @click="openEvent"
          >
            {{ isOpeningEvent ? 'Apro...' : 'Apri' }}
          </button>
        </div>
      </div>
      <div class="event-banner-overlay">
        <div class="event-banner-text">
          <span class="event-banner-loc">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 6-9 12-9 12s-9-6-9-12a9 9 0 0 1 18 0z" /><circle cx="12" cy="10" r="3" /></svg>
            {{ event?.location }}
          </span>
          <strong class="event-banner-title">{{ event?.title }}</strong>
        </div>
      </div>
      <a
        v-if="locationPhoto"
        class="event-banner-credit"
        :href="locationPhoto.authorUrl"
        target="_blank"
        rel="noopener noreferrer"
      >
        Foto: {{ locationPhoto.authorName }} / Unsplash
      </a>
    </div>

    <!-- Fallback toolbar when no hero -->
    <div v-else class="page-toolbar">
      <button class="secondary-button" type="button" @click="router.push('/events')">
        ← Torna agli eventi
      </button>
      <div v-if="event" class="event-status-actions">
        <span class="pill">{{ statusLabelMap[event.status] ?? event.status }}</span>
        <button
          v-if="canEditEvent"
          class="edit-event-button"
          type="button"
          :disabled="isSavingEvent"
          @click="openEditEvent"
        >
          Modifica
        </button>
        <button
          v-if="canOpenEvent"
          class="open-event-button"
          type="button"
          :disabled="isOpeningEvent"
          @click="openEvent"
        >
          {{ isOpeningEvent ? 'Apro...' : 'Apri' }}
        </button>
      </div>
    </div>

    <p v-if="eventError" class="error-text page-feedback">{{ eventError }}</p>

    <div v-if="event" class="detail-layout">
      <!-- Main column: volunteers table -->
      <div class="detail-main">
        <section class="surface-panel volunteer-panel">
          <div class="panel-header">
            <div class="title-with-stats">
              <span class="section-title">Volontari</span>
              <div class="stat-chips">
                <span class="pill">{{ counts.invited }} invitati</span>
                <span class="pill pill--available">{{ counts.available }} disponibili</span>
                <span class="pill pill--danger">{{ counts.unavailable }} non disp.</span>
                <span class="pill pill--staffed">{{ counts.staffed }} in staff</span>
              </div>
            </div>
          </div>

          <transition name="fade">
            <div v-if="tableSuccess" class="alert alert--success panel-feedback">
              <span class="alert-icon">✓</span>
              <span>{{ tableSuccess }}</span>
            </div>
          </transition>
          <transition name="fade">
            <div v-if="tableError" class="alert alert--error panel-feedback">
              <span class="alert-icon">!</span>
              <span>{{ tableError }}</span>
            </div>
          </transition>
          <div v-if="staffNudge" class="alert alert--info panel-feedback">
            <span class="alert-icon">i</span>
            <span>{{ staffNudge }}</span>
          </div>

          <div v-if="isLoadingInvitations" class="muted panel-pad">Caricamento…</div>

          <div v-else-if="rows.length" class="vol-table vol-table--flush">
            <div class="vol-thead">
              <label class="vol-check">
                <input type="checkbox" :checked="allSelected" @change="toggleSelectAll" />
              </label>
              <span>Volontario</span>
              <span class="vol-col-state">Stato</span>
            </div>

            <label
              v-for="row in rows"
              :key="row.volunteer.id"
              class="vol-trow"
              :class="{
                selected: selectedIds.has(row.volunteer.id),
                'menu-open': openInvitationMenuId === row.invitation.id,
              }"
            >
              <span class="vol-check">
                <input
                  type="checkbox"
                  :checked="selectedIds.has(row.volunteer.id)"
                  @change="toggleRow(row.volunteer.id)"
                />
              </span>
              <div class="vol-identity">
                <strong>{{ row.volunteer.full_name }}</strong>
                <span class="muted text-sm">{{ row.volunteer.phone_e164 }}</span>
                <span v-if="row.invitation.responded_at" class="muted text-xs">
                  Risposto: {{ formatDateTime(row.invitation.responded_at) }}
                </span>
              </div>
              <div class="vol-col-state">
                <div class="invitation-state-control" @click.stop>
                  <span :class="['pill', stateMeta[row.state].pill]">{{ stateMeta[row.state].label }}</span>
                  <button
                    v-if="row.state !== 'staffed'"
                    class="state-menu-button"
                    type="button"
                    aria-label="Cambia stato candidatura"
                    :aria-expanded="openInvitationMenuId === row.invitation.id"
                    :disabled="updatingInvitationId === row.invitation.id"
                    @click.stop.prevent="toggleInvitationMenu(row.invitation.id)"
                  >
                    <svg viewBox="0 0 16 16" aria-hidden="true">
                      <path d="M4 6l4 4 4-4" />
                    </svg>
                  </button>
                  <div
                    v-if="row.state !== 'staffed' && openInvitationMenuId === row.invitation.id"
                    class="state-menu"
                    role="menu"
                  >
                    <button
                      v-for="option in invitationStatusOptionsFor(row)"
                      :key="option.response"
                      type="button"
                      role="menuitem"
                      :disabled="updatingInvitationId === row.invitation.id"
                      @click.stop.prevent="updateInvitationStatus(row, option.response)"
                    >
                      {{ option.label }}
                    </button>
                  </div>
                </div>
              </div>
            </label>
          </div>

          <div v-else class="empty-state">
            <p class="muted">Nessun volontario invitato ancora.</p>
          </div>
        </section>

        <!-- Message history -->
        <section class="surface-panel">
          <div class="panel-header">
            <span class="section-title">Storico messaggi</span>
            <span class="pill">{{ messages.length }}</span>
          </div>

          <div v-if="messages.length" class="msg-history">
            <div v-for="m in messages" :key="m.id" class="msg-item">
              <div class="msg-head">
                <span class="pill text-xs">{{ kindLabelMap[m.kind] ?? m.kind }}</span>
                <strong class="msg-to">{{ m.recipient_name ?? formatPhoneList(m.to_phone) }}</strong>
                <span v-if="m.to_phone?.length" class="muted text-xs">{{ formatPhoneList(m.to_phone) }}</span>
                <span
                  class="pill text-xs"
                  :class="m.status === 'sent' ? 'pill--success' : 'pill--danger'"
                >
                  {{ m.status === 'sent' ? 'Inviato' : 'Fallito' }}
                </span>
                <span class="muted text-xs msg-time">{{ formatDateTimeFull(m.created_at) }}</span>
              </div>
              <p class="msg-body">{{ m.body }}</p>
            </div>
          </div>

          <div v-else class="panel-pad muted">Nessun messaggio inviato ancora.</div>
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
          <button class="rail-row rail-row--button" type="button" @click="openManualAdd">
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M19 8v6M16 11h6" /></svg>
            <span class="rail-value rail-action">Aggiungi disponibilità</span>
          </button>
          <button
            class="rail-row rail-row--button"
            type="button"
            :disabled="counts.staffed === 0"
            :title="counts.staffed === 0 ? 'Aggiungi prima dei volontari allo staff' : ''"
            @click="openStaffMessage()"
          >
            <svg class="rail-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" /></svg>
            <span class="rail-value rail-action">Invia messaggio allo staff</span>
          </button>
          <p v-if="counts.staffed === 0" class="rail-note rail-hint">
            Nessun volontario in staff. Seleziona dei volontari disponibili e premi “Metti in staff” per poterli contattare.
          </p>
        </div>

        <div class="rail-group">
          <span class="rail-label">Candidature</span>
          <div class="rail-row">
            <span class="rail-dot rail-dot--available" aria-hidden="true" />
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

    <div v-if="isEditModalOpen" class="modal-backdrop" @click.self="closeEditEvent">
      <section class="modal-sheet">
        <header class="modal-head">
          <div class="breadcrumb">
            <span>Eventi</span>
            <span class="sep">/</span>
            <span class="breadcrumb-active">Modifica evento</span>
          </div>
          <button class="modal-close" type="button" aria-label="Chiudi" @click="closeEditEvent">×</button>
        </header>

        <form class="edit-event-form" @submit.prevent="saveEventChanges">
          <div class="edit-grid">
            <label class="edit-field edit-field--wide">
              <span class="edit-label">Titolo</span>
              <input v-model="editForm.title" type="text" required minlength="3" maxlength="255" />
            </label>

            <label class="edit-field">
              <span class="edit-label">Tipo</span>
              <select v-model="editForm.type">
                <option value="tour_prevenzione">Tour prevenzione</option>
                <option value="raccolta_fondi">Raccolta fondi</option>
                <option value="altro">Altro</option>
              </select>
            </label>

            <label class="edit-field edit-field--wide">
              <span class="edit-label">Luogo</span>
              <input v-model="editForm.location" type="text" required minlength="2" maxlength="255" />
            </label>

            <label class="edit-field">
              <span class="edit-label">Data</span>
              <input v-model="editForm.date" type="date" required />
            </label>

            <label class="edit-field">
              <span class="edit-label">Inizio</span>
              <input v-model="editForm.start_time" type="time" required />
            </label>

            <label class="edit-field">
              <span class="edit-label">Fine</span>
              <input v-model="editForm.end_time" type="time" required />
            </label>

            <label class="edit-field">
              <span class="edit-label">Posti richiesti</span>
              <input v-model.number="editForm.slots_needed" type="number" min="1" max="500" required />
            </label>

            <label class="edit-field edit-field--wide">
              <span class="edit-label">Note</span>
              <textarea v-model="editForm.notes" rows="4" placeholder="Dettagli operativi" />
            </label>
          </div>

          <footer class="modal-foot">
            <span class="muted text-sm">Puoi modificare un evento solo quando e in stato Bozza.</span>
            <div class="foot-actions">
              <button class="ghost-button" type="button" @click="closeEditEvent">Annulla</button>
              <button class="primary-button" type="submit" :disabled="isSavingEvent">
                {{ isSavingEvent ? 'Salvataggio...' : 'Salva modifiche' }}
              </button>
            </div>
          </footer>
        </form>
      </section>
    </div>

    <!-- Manual volunteer add modal -->
    <div v-if="isManualAddOpen" class="modal-backdrop" @click.self="closeManualAdd">
      <section class="modal-sheet modal-sheet--wide">
        <header class="modal-head">
          <div class="breadcrumb">
            <span>Staff</span>
            <span class="sep">/</span>
            <span class="breadcrumb-active">Aggiungi disponibilità</span>
          </div>
          <button class="modal-close" type="button" aria-label="Chiudi" @click="closeManualAdd">×</button>
        </header>

        <div class="manual-add-modal">
          <div class="compose-picker">
            <div class="composer-head">
              <p class="composer-label">Volontari</p>
              <button
                v-if="uninvitedVolunteers.length > 0"
                class="ghost-button ghost-button--xs"
                type="button"
                @click="toggleSelectAllManualAdd"
              >
                {{ allManualAddSelected ? 'Deseleziona tutti' : 'Seleziona tutti' }}
              </button>
            </div>
            <p v-if="isLoadingVolunteers" class="muted muted-line">Caricamento…</p>
            <p v-else-if="uninvitedVolunteers.length === 0" class="muted muted-line">
              Tutti i volontari sono già presenti in questo evento.
            </p>
            <ul v-else class="list invite-list">
              <li
                v-for="vol in uninvitedVolunteers"
                :key="vol.id"
                class="volunteer-row"
                :class="{ selected: manualAddSelectedIds.has(vol.id) }"
                @click="toggleManualAdd(vol.id)"
              >
                <div>
                  <strong>{{ vol.full_name }}</strong>
                  <p class="muted text-sm">{{ vol.phone_e164 }}</p>
                </div>
                <div class="header-actions">
                  <span v-if="vol.whatsapp_opt_in" class="pill pill--success text-xs">WA</span>
                  <span class="check-mark">{{ manualAddSelectedIds.has(vol.id) ? '✓' : '' }}</span>
                </div>
              </li>
            </ul>
          </div>

          <div class="manual-status-panel">
            <p class="composer-label">Stato iniziale</p>
            <label
              v-for="option in invitationStatusOptions"
              :key="option.response"
              class="manual-status-option"
              :class="{ selected: manualAddStatus === option.response }"
            >
              <input v-model="manualAddStatus" type="radio" :value="option.response" />
              <span :class="['pill', option.response === 'accepted' ? 'pill--available' : 'pill--danger']">
                {{ option.label }}
              </span>
            </label>
            <p class="muted text-sm">
              I volontari saranno aggiunti all'evento senza inviare messaggi WhatsApp.
            </p>
          </div>
        </div>

        <footer class="modal-foot">
          <span class="muted text-sm">
            {{ manualAddSelectedIds.size }} selezionati
            <span v-if="manualAddError" class="error-text"> · {{ manualAddError }}</span>
          </span>
          <div class="foot-actions">
            <button class="ghost-button" type="button" @click="closeManualAdd">Annulla</button>
            <button
              class="primary-button"
              type="button"
              :disabled="manualAddSelectedIds.size === 0 || isAddingManualVolunteers"
              @click="addManualVolunteers"
            >
              {{ isAddingManualVolunteers ? 'Aggiungo…' : 'Aggiungi disponibilità' }}
            </button>
          </div>
        </footer>
      </section>
    </div>

    <!-- Invite modal -->
    <div v-if="isInviteOpen" class="modal-backdrop" @click.self="closeInvite">
      <section class="modal-sheet modal-sheet--wide">
        <header class="modal-head">
          <div class="breadcrumb">
            <span>Volontari</span>
            <span class="sep">/</span>
            <span class="breadcrumb-active">Invita</span>
          </div>
          <button class="modal-close" type="button" aria-label="Chiudi" @click="closeInvite">×</button>
        </header>

        <div class="compose-modal">
          <!-- Left: recipient picker -->
          <div class="compose-picker">
            <div class="composer-head">
              <p class="composer-label">Destinatari</p>
              <button
                v-if="uninvitedVolunteers.length > 0"
                class="ghost-button ghost-button--xs"
                type="button"
                @click="toggleSelectAllInvites"
              >
                {{ allUninvitedSelected ? 'Deseleziona tutti' : 'Seleziona tutti' }}
              </button>
              <button
                v-if="uninvitedVolunteers.length > 0"
                class="primary-button ghost-button--xs"
                type="button"
                :disabled="isSendingInvitations"
                @click="inviteAllWithOneClick"
              >
                Invita tutti ora
              </button>
            </div>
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
                  <p v-if="vol.email" class="muted text-sm">{{ vol.email }}</p>
                </div>
                <div class="header-actions">
                  <span v-if="vol.whatsapp_opt_in" class="pill pill--success text-xs">WA</span>
                  <span v-if="vol.email" class="pill text-xs">Email</span>
                  <span class="check-mark">{{ inviteSelectedIds.has(vol.id) ? '✓' : '' }}</span>
                </div>
              </li>
            </ul>
          </div>

          <!-- Middle: message editor -->
          <div class="compose-editor">
            <div class="composer-head">
              <p class="composer-label">Messaggio WhatsApp</p>
              <button class="ghost-button ghost-button--xs" type="button" @click="resetInviteTemplate">↺ Ripristina</button>
            </div>
            <label class="field">
              <span>Oggetto email</span>
              <input v-model="inviteEmailSubject" type="text" placeholder="Oggetto dell'email" />
            </label>
            <textarea ref="inviteEditor" v-model="inviteTemplate" class="message-editor" rows="12" />
            <div class="var-toolbar">
              <span class="var-toolbar-label">Aggiungi un campo automatico:</span>
              <div class="var-chips">
                <button
                  v-for="v in INVITE_VARIABLES"
                  :key="v.token"
                  class="var-chip"
                  type="button"
                  :title="v.hint"
                  @click="insertVariable('invite', v.token)"
                >
                  + {{ v.label }}
                </button>
              </div>
            </div>
          </div>

          <!-- Right: preview -->
          <div class="compose-preview">
            <p class="composer-label">Anteprima</p>
            <div class="wa-bubble-wrap">
              <div class="wa-bubble">
                <pre class="wa-text">{{ invitePreview }}</pre>
              </div>
            </div>
          </div>
        </div>

        <footer class="modal-foot">
          <span class="muted text-sm">
            {{ inviteSelectedIds.size }} selezionati
            <span v-if="inviteError" class="error-text"> · {{ inviteError }}</span>
          </span>
          <div class="foot-actions">
            <button class="ghost-button" type="button" @click="closeInvite">Annulla</button>
            <button
              class="secondary-button"
              type="button"
              :disabled="inviteSelectedIds.size === 0 || inviteEmailRecipients.length === 0 || isSendingInvitations || isSendingInviteEmails"
              @click="sendInvitationsByEmail"
            >
              {{ isSendingInviteEmails ? 'Invio email…' : `Invia email (${inviteEmailRecipients.length})` }}
            </button>
            <button
              class="primary-button"
              type="button"
              :disabled="inviteSelectedIds.size === 0 || isSendingInvitations || isSendingInviteEmails"
              @click="sendInvitations"
            >
              {{ isSendingInvitations ? 'Invio…' : inviteSelectedIds.size ? `Invia ${formatCount(inviteSelectedIds.size, 'invito', 'inviti')}` : 'Invia WhatsApp' }}
            </button>
          </div>
        </footer>
      </section>
    </div>

    <!-- Staff message modal -->
    <div v-if="isMsgOpen" class="modal-backdrop" @click.self="closeStaffMessage">
      <section class="modal-sheet modal-sheet--wide">
        <header class="modal-head">
          <div class="breadcrumb">
            <span>Staff</span>
            <span class="sep">/</span>
            <span class="breadcrumb-active">Invia messaggio</span>
          </div>
          <button class="modal-close" type="button" aria-label="Chiudi" @click="closeStaffMessage">×</button>
        </header>

        <div class="compose-modal">
          <!-- Left: recipients (read-only list) -->
          <div class="compose-picker">
            <p class="composer-label">Destinatari ({{ msgRecipients.length }})</p>
            <div v-if="msgRecipients.length === 0" class="alert alert--info">
              <span class="alert-icon">i</span>
              <span>Nessun volontario in staff da contattare. Chiudi e metti prima dei volontari in staff.</span>
            </div>
            <ul v-else class="list invite-list">
              <li v-for="vol in msgRecipients" :key="vol.id" class="volunteer-row">
                <div>
                  <strong>{{ vol.full_name }}</strong>
                  <p class="muted text-sm">{{ vol.phone_e164 }}</p>
                  <p v-if="vol.email" class="muted text-sm">{{ vol.email }}</p>
                </div>
                <div>
                  <span v-if="vol.whatsapp_opt_in" class="pill pill--success text-xs">WA</span>
                  <span v-if="vol.email" class="pill text-xs">Email</span>
                </div>
              </li>
            </ul>
          </div>

          <!-- Middle: editor -->
          <div class="compose-editor">
            <div class="composer-head">
              <p class="composer-label">Messaggio WhatsApp</p>
              <button class="ghost-button ghost-button--xs" type="button" @click="resetStaffTemplate">↺ Ripristina</button>
            </div>
            <label class="field">
              <span>Oggetto email</span>
              <input v-model="msgEmailSubject" type="text" placeholder="Oggetto dell'email" />
            </label>
            <textarea ref="staffEditor" v-model="staffTemplate" class="message-editor" rows="12" />
            <div class="var-toolbar">
              <span class="var-toolbar-label">Aggiungi un campo automatico:</span>
              <div class="var-chips">
                <button
                  v-for="v in STAFF_VARIABLES"
                  :key="v.token"
                  class="var-chip"
                  type="button"
                  :title="v.hint"
                  @click="insertVariable('staff', v.token)"
                >
                  + {{ v.label }}
                </button>
              </div>
            </div>
          </div>

          <!-- Right: preview -->
          <div class="compose-preview">
            <p class="composer-label">Anteprima</p>
            <div class="wa-bubble-wrap">
              <div class="wa-bubble">
                <pre class="wa-text">{{ staffMsgPreview }}</pre>
              </div>
            </div>
          </div>
        </div>

        <footer class="modal-foot">
          <span class="muted text-sm">
            {{ msgRecipients.length }} destinatari
            <span v-if="msgError" class="error-text"> · {{ msgError }}</span>
          </span>
          <div class="foot-actions">
            <button class="ghost-button" type="button" @click="closeStaffMessage">Annulla</button>
            <button
              class="secondary-button"
              type="button"
              :disabled="msgEmailRecipients.length === 0 || !staffTemplate.trim() || isSendingMsg || isSendingMsgEmail"
              @click="sendStaffEmail"
            >
              {{ isSendingMsgEmail ? 'Invio email…' : `Invia email a ${msgEmailRecipients.length || ''}` }}
            </button>
            <button
              class="primary-button"
              type="button"
              :disabled="msgRecipients.length === 0 || !staffTemplate.trim() || isSendingMsg || isSendingMsgEmail"
              @click="sendStaffMessage"
            >
              {{ isSendingMsg ? 'Invio…' : `Invia WhatsApp a ${msgRecipients.length || ''}` }}
            </button>
          </div>
        </footer>
      </section>
    </div>

    <!-- Floating bulk action bar (overlays content, no layout shift) -->
    <transition name="bulkbar">
      <div v-if="selectedIds.size > 0" class="bulk-float" role="toolbar">
        <span class="bulk-count">{{ selectedIds.size }} selezionati</span>
        <span class="bulk-divider" />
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
        <button
          v-if="canMessageSelection"
          class="secondary-button"
          type="button"
          @click="openStaffMessage(selectedRows.map((r) => r.volunteer.id))"
        >
          Invia messaggio
        </button>
        <button class="ghost-button ghost-button--xs" type="button" @click="selectedIds = new Set()">
          Annulla
        </button>
      </div>
    </transition>
  </StaffShell>
</template>

<style scoped>
.pill--available {
  background: rgba(255, 176, 32, 0.14);
  color: #9a6300;
  border-color: rgba(255, 176, 32, 0.34);
}

.pill--staffed {
  background: rgba(63, 166, 106, 0.1);
  color: #2d7a4f;
  border-color: rgba(63, 166, 106, 0.25);
}

.rail-dot--available {
  background: #ffb020;
}

.event-status-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
}

.open-event-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 28px;
  padding: 0.22rem 0.7rem;
  border: 1px solid rgba(63, 166, 106, 0.28);
  border-radius: 999px;
  background: rgba(63, 166, 106, 0.12);
  color: #2d7a4f;
  cursor: pointer;
  font-size: 0.78rem;
  font-weight: 600;
}

.edit-event-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 28px;
  padding: 0.22rem 0.7rem;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  background: var(--paper);
  color: var(--ink);
  cursor: pointer;
  font-size: 0.78rem;
  font-weight: 600;
}

.edit-event-button:hover:not(:disabled) {
  background: var(--surface-hover);
}

.edit-event-button:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.open-event-button:hover:not(:disabled) {
  background: rgba(63, 166, 106, 0.18);
  border-color: rgba(63, 166, 106, 0.42);
}

.open-event-button:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.open-event-button--onhero {
  background: rgba(63, 166, 106, 0.88);
  border-color: rgba(255, 255, 255, 0.28);
  color: #fff;
}

.edit-event-button--onhero {
  background: rgba(255, 255, 255, 0.92);
  border-color: rgba(255, 255, 255, 0.48);
}

.edit-event-button--onhero:hover:not(:disabled) {
  background: #fff;
}

.open-event-button--onhero:hover:not(:disabled) {
  background: rgba(45, 122, 79, 0.92);
  border-color: rgba(255, 255, 255, 0.4);
}

.edit-event-form {
  display: grid;
  gap: 1.2rem;
  padding: 0.5rem 0.35rem 0.25rem;
}

.edit-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem 1.1rem;
}

.edit-field {
  display: grid;
  gap: 0.45rem;
}

.edit-field--wide {
  grid-column: 1 / -1;
}

.edit-label {
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--ink-soft);
}

.edit-field input,
.edit-field select,
.edit-field textarea {
  width: 100%;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--paper);
  color: var(--ink);
  font: inherit;
  padding: 0.62rem 0.75rem;
}

.edit-field textarea {
  resize: vertical;
}

.volunteer-panel {
  overflow: visible;
  position: relative;
  z-index: 5;
}

.vol-trow {
  position: relative;
}

.vol-trow.menu-open {
  z-index: 30;
}

.vol-table--flush {
  overflow: visible;
}

.vol-col-state {
  overflow: visible;
}

.invitation-state-control {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.state-menu-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border: 1px solid rgba(214, 69, 69, 0.25);
  border-radius: 999px;
  background: rgba(214, 69, 69, 0.08);
  color: #c0392b;
  cursor: pointer;
}

.state-menu-button:hover:not(:disabled),
.state-menu-button[aria-expanded='true'] {
  background: rgba(214, 69, 69, 0.14);
  border-color: rgba(214, 69, 69, 0.38);
}

.state-menu-button:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.state-menu-button svg {
  width: 14px;
  height: 14px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.state-menu {
  position: absolute;
  top: calc(100% + 0.35rem);
  right: 0;
  z-index: 1000;
  min-width: 170px;
  padding: 0.25rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--paper);
  box-shadow: var(--shadow-pop);
}

.state-menu button {
  display: flex;
  width: 100%;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--ink);
  cursor: pointer;
  padding: 0.45rem 0.55rem;
  text-align: left;
  font: inherit;
  font-size: 0.84rem;
}

.state-menu button:hover:not(:disabled) {
  background: var(--surface-hover);
}

.manual-add-modal {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(260px, 0.8fr);
  gap: 1rem;
  min-height: 420px;
}

.manual-status-panel {
  display: grid;
  align-content: start;
  gap: 0.75rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--surface);
  padding: 1rem;
}

.manual-status-option {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--paper);
  cursor: pointer;
  padding: 0.75rem;
}

.manual-status-option.selected {
  border-color: rgba(94, 92, 230, 0.42);
  box-shadow: 0 0 0 3px rgba(94, 92, 230, 0.1);
}

.manual-status-option input {
  margin: 0;
}

@media (max-width: 720px) {
  .edit-grid {
    grid-template-columns: 1fr;
  }

  .manual-add-modal {
    grid-template-columns: 1fr;
    min-height: auto;
  }

  .state-menu {
    left: 0;
    right: auto;
  }
}
</style>
