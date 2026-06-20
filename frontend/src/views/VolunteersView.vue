<script setup lang="ts">
import axios from 'axios'
import * as XLSX from 'xlsx'
import { computed, onMounted, reactive, ref } from 'vue'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'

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
  created_at: string
  updated_at: string
}

type ParticipationFilter = 'all' | 'assigned' | 'unassigned' | 'veteran'
type WhatsappFilter = 'all' | 'active' | 'inactive'

type VolunteerImportDraft = {
  rowId: string
  sourceRow: number
  full_name: string
  phone_e164: string
  email: string
  whatsapp_opt_in: boolean
  errors: string[]
}

type VolunteerImportResult = {
  created: Volunteer[]
  updated: Volunteer[]
  skipped: Array<{
    index: number
    full_name: string
    phone_e164: string
    reason: string
  }>
}

type VolunteerGroupSummary = {
  event_id: string
  title: string
  location: string
  starts_at: string
  ends_at: string
  status: string
  participation_status: 'available' | 'staff' | null
  slots_needed: number
  selected_count: number
  is_assignable: boolean
  unavailable_reason: string | null
}

type InvitationRead = {
  id: string
  event_id: string
  volunteer_id: string
  response: 'pending' | 'accepted' | 'declined'
  note: string | null
  responded_at: string | null
  expires_at: string
  signed_token: string
  response_url: string
}

type WhatsAppMessageResponse = {
  received: boolean
}

type WhatsAppMessagesResponse = {
  messages: WhatsAppMessageResponse[]
}

type VolunteerDetailResponse = {
  volunteer: Volunteer
  associated_groups: VolunteerGroupSummary[]
  available_groups: VolunteerGroupSummary[]
}

type EditableField = 'full_name' | 'phone_e164' | 'email'

type VolunteerSortKey =
  | 'full_name'
  | 'phone_e164'
  | 'assignment_count'
  | 'volunteered_hours'
  | 'last_event_at'
  | 'whatsapp_opt_in'

type SortDirection = 'asc' | 'desc'

const volunteers = ref<Volunteer[]>([])
const isLoading = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const isAddContactFormVisible = ref(false)
const isContactSubmitting = ref(false)
const editingContactId = ref<string | null>(null)
const participationFilter = ref<ParticipationFilter>('all')
const whatsappFilter = ref<WhatsappFilter>('all')
const searchQuery = ref('')
const volunteerSortKey = ref<VolunteerSortKey>('full_name')
const volunteerSortDirection = ref<SortDirection>('asc')

const contactForm = reactive({
  full_name: '',
  phone: '',
  email: '',
  whatsapp_opt_in: true,
})

const isEditingContact = computed(() => editingContactId.value !== null)

const importMessage = ref('')

const fileInput = ref<HTMLInputElement | null>(null)
const isImportModalOpen = ref(false)
const importRows = ref<VolunteerImportDraft[]>([])
const importFileName = ref('')
const isImportSubmitting = ref(false)

const isVolunteerModalOpen = ref(false)
const isVolunteerDetailLoading = ref(false)
const isAssigningGroup = ref(false)
const volunteerDetailError = ref('')
const selectedVolunteerDetail = ref<VolunteerDetailResponse | null>(null)
const selectedGroupEventId = ref('')

const isGroupAssignable = (group: VolunteerGroupSummary): boolean => {
  return group.is_assignable && group.selected_count < group.slots_needed
}

const firstAssignableGroupId = (groups: VolunteerGroupSummary[]): string => {
  return groups.find((group) => isGroupAssignable(group))?.event_id ?? ''
}

const selectedAvailableGroup = computed(() => {
  return selectedVolunteerDetail.value?.available_groups.find((group) => group.event_id === selectedGroupEventId.value) ?? null
})

const canAssignSelectedGroup = computed(() => {
  return Boolean(selectedAvailableGroup.value && isGroupAssignable(selectedAvailableGroup.value) && !isAssigningGroup.value)
})

const DEFAULT_INVITE_TEMPLATE = `Ciao {nome}! 👋

Ti invitiamo come volontario LILT all'evento:

📍 {titolo}
📅 {data}
🕐 {orario}
📌 {luogo}

Conferma al responsabile dell'evento.

Grazie! — Staff LILT`

const phoneHeaders = ['telefono', 'phone', 'cellulare', 'mobile', 'tel']
const fullNameHeaders = ['nomecognome', 'fullname', 'full_name', 'nominativo']
const nameHeaders = ['nome', 'name', 'first_name']
const surnameHeaders = ['cognome', 'surname', 'lastname', 'last_name']
const emailHeaders = ['email', 'mail', 'e-mail']
const optInHeaders = ['whatsappoptin', 'optin', 'consensowhatsapp', 'whatsapp']

const normalizeHeader = (value: unknown): string => {
  return String(value ?? '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[^a-z0-9]+/g, '')
}

const normalizePhone = (value: unknown): string => {
  const raw = String(value ?? '').trim()
  if (!raw) {
    return ''
  }

  const withoutExtraChars = raw.replace(/[()\s\-.]/g, '')
  if (withoutExtraChars.startsWith('00')) {
    return `+${withoutExtraChars.slice(2).replace(/[^0-9]/g, '')}`
  }
  if (withoutExtraChars.startsWith('+')) {
    return `+${withoutExtraChars.slice(1).replace(/[^0-9]/g, '')}`
  }

  return withoutExtraChars.replace(/[^0-9]/g, '')
}

const parseOptIn = (value: unknown): boolean => {
  const normalized = String(value ?? '').trim().toLowerCase()
  if (!normalized) {
    return true
  }

  return !['0', 'false', 'no', 'n', 'off'].includes(normalized)
}

const rowErrors = (row: Pick<VolunteerImportDraft, 'full_name' | 'phone_e164'>): string[] => {
  const errors: string[] = []
  if (!row.full_name.trim()) {
    errors.push('Nome e cognome mancanti')
  }
  if (!row.phone_e164.trim()) {
    errors.push('Telefono mancante')
  }
  return errors
}

const buildDraft = (
  sourceRow: number,
  fullName: unknown,
  phone: unknown,
  email: unknown,
  whatsappOptIn: unknown,
): VolunteerImportDraft => {
  const draft: VolunteerImportDraft = {
    rowId: `${sourceRow}-${Math.random().toString(16).slice(2)}`,
    sourceRow,
    full_name: String(fullName ?? '').trim(),
    phone_e164: normalizePhone(phone),
    email: String(email ?? '').trim(),
    whatsapp_opt_in: parseOptIn(whatsappOptIn),
    errors: [],
  }
  draft.errors = rowErrors(draft)
  return draft
}

const findHeaderIndex = (headers: string[], aliases: string[]): number => {
  return headers.findIndex((header) => aliases.includes(header))
}

const participationStatusMeta = (status: VolunteerGroupSummary['participation_status']) => {
  if (status === 'staff') return { label: 'In staff', className: 'pill--staffed' }
  if (status === 'available') return { label: 'Disponibile', className: 'pill--available' }
  return { label: '', className: '' }
}

const formatDate = (value: string): string => {
  const date = new Date(value)
  return new Intl.DateTimeFormat('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(date)
}

const formatHours = (value: number): string => {
  if (Number.isInteger(value)) {
    return String(value)
  }
  return value.toFixed(1).replace('.', ',')
}

const participationTabs = computed(() => {
  const base: Array<{ key: ParticipationFilter; label: string }> = [
    { key: 'all', label: 'Tutti' },
    { key: 'assigned', label: 'Con eventi' },
    { key: 'unassigned', label: 'Senza eventi' },
    { key: 'veteran', label: 'Veterani' },
  ]

  return base.map((tab) => ({
    ...tab,
    count:
      tab.key === 'all'
        ? volunteers.value.length
        : volunteers.value.filter((volunteer) => {
            if (tab.key === 'assigned') return volunteer.assignment_count > 0
            if (tab.key === 'unassigned') return volunteer.assignment_count === 0
            return volunteer.assignment_count >= 3 || volunteer.volunteered_hours >= 12
          }).length,
  }))
})

const filteredVolunteers = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()

  return volunteers.value.filter((volunteer) => {
    if (participationFilter.value === 'assigned' && volunteer.assignment_count === 0) return false
    if (participationFilter.value === 'unassigned' && volunteer.assignment_count > 0) return false
    if (
      participationFilter.value === 'veteran'
      && volunteer.assignment_count < 3
      && volunteer.volunteered_hours < 12
    ) return false

    if (whatsappFilter.value === 'active' && !volunteer.whatsapp_opt_in) return false
    if (whatsappFilter.value === 'inactive' && volunteer.whatsapp_opt_in) return false

    if (q) {
      const haystack = `${volunteer.full_name} ${volunteer.phone_e164} ${volunteer.email ?? ''} ${volunteer.last_event_title ?? ''}`.toLowerCase()
      if (!haystack.includes(q)) return false
    }

    return true
  })
})

const sortedFilteredVolunteers = computed(() => {
  const direction = volunteerSortDirection.value === 'asc' ? 1 : -1

  return [...filteredVolunteers.value].sort((a, b) => {
    if (volunteerSortKey.value === 'last_event_at') {
      const aValue = a.last_event_at ? new Date(a.last_event_at).getTime() : -Infinity
      const bValue = b.last_event_at ? new Date(b.last_event_at).getTime() : -Infinity
      return (aValue - bValue) * direction
    }

    if (volunteerSortKey.value === 'whatsapp_opt_in') {
      return (Number(a.whatsapp_opt_in) - Number(b.whatsapp_opt_in)) * direction
    }

    const aValue = a[volunteerSortKey.value]
    const bValue = b[volunteerSortKey.value]

    if (typeof aValue === 'number' && typeof bValue === 'number') {
      return (aValue - bValue) * direction
    }

    return String(aValue).localeCompare(String(bValue), 'it-IT', { sensitivity: 'base' }) * direction
  })
})

const toggleVolunteerSort = (key: VolunteerSortKey) => {
  if (volunteerSortKey.value === key) {
    volunteerSortDirection.value = volunteerSortDirection.value === 'asc' ? 'desc' : 'asc'
    return
  }

  volunteerSortKey.value = key
  volunteerSortDirection.value = key === 'last_event_at' ? 'desc' : 'asc'
}

const volunteerSortIndicator = (key: VolunteerSortKey) => {
  if (volunteerSortKey.value !== key) return ''
  return volunteerSortDirection.value === 'asc' ? '▲' : '▼'
}

const hasActiveFilters = computed(
  () => participationFilter.value !== 'all' || whatsappFilter.value !== 'all' || searchQuery.value.trim() !== '',
)

const clearFilters = () => {
  participationFilter.value = 'all'
  whatsappFilter.value = 'all'
  searchQuery.value = ''
}

const formatDateTime = (value: string): string => {
  const date = new Date(value)
  return new Intl.DateTimeFormat('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date)
}

const formatTime = (value: string): string => {
  return new Date(value).toLocaleTimeString('it-IT', { hour: '2-digit', minute: '2-digit', hour12: false })
}

const fillInviteTemplate = (template: string, volunteer: Volunteer, event: VolunteerGroupSummary, link = ''): string => {
  const date = formatDate(event.starts_at)
  return template
    .replace(/{nome}/g, volunteer.full_name.split(' ')[0])
    .replace(/{cognome}/g, volunteer.full_name.split(' ').slice(1).join(' '))
    .replace(/{titolo}/g, event.title)
    .replace(/{data}/g, date)
    .replace(/{orario}/g, `${formatTime(event.starts_at)} – ${formatTime(event.ends_at)}`)
    .replace(/{luogo}/g, event.location)
    .replace(/{link}/g, link || 'https://lilt.it/r/…')
}

const groupOptionLabel = (group: VolunteerGroupSummary): string => {
  const baseLabel = `${group.title} - ${formatDateTime(group.starts_at)} (${group.selected_count}/${group.slots_needed})`
  return group.unavailable_reason ? `${baseLabel} - ${group.unavailable_reason}` : baseLabel
}

const parseUploadedFile = async (file: File): Promise<VolunteerImportDraft[]> => {
  const fileBuffer = await file.arrayBuffer()
  const workbook = XLSX.read(fileBuffer, { type: 'array' })
  const firstSheetName = workbook.SheetNames[0]
  if (!firstSheetName) {
    throw new Error('Il file non contiene fogli leggibili')
  }

  const worksheet = workbook.Sheets[firstSheetName]
  const rows = XLSX.utils.sheet_to_json<unknown[]>(worksheet, {
    header: 1,
    raw: false,
    defval: '',
  })

  if (rows.length === 0) {
    throw new Error('Il file e vuoto')
  }

  const firstRow = rows[0].map((cell) => String(cell ?? '').trim())
  const normalizedFirstRow = firstRow.map((cell) => normalizeHeader(cell))
  const knownHeaderSet = new Set([
    ...phoneHeaders,
    ...fullNameHeaders,
    ...nameHeaders,
    ...surnameHeaders,
    ...emailHeaders,
    ...optInHeaders,
  ])
  const hasHeader = normalizedFirstRow.some((header) => knownHeaderSet.has(header))

  const drafts: VolunteerImportDraft[] = []
  if (hasHeader) {
    const phoneIndex = findHeaderIndex(normalizedFirstRow, phoneHeaders)
    const fullNameIndex = findHeaderIndex(normalizedFirstRow, fullNameHeaders)
    const nameIndex = findHeaderIndex(normalizedFirstRow, nameHeaders)
    const surnameIndex = findHeaderIndex(normalizedFirstRow, surnameHeaders)
    const emailIndex = findHeaderIndex(normalizedFirstRow, emailHeaders)
    const optInIndex = findHeaderIndex(normalizedFirstRow, optInHeaders)

    for (let i = 1; i < rows.length; i += 1) {
      const row = rows[i].map((cell) => String(cell ?? '').trim())
      const fullNameFromSingleCell = fullNameIndex >= 0 ? row[fullNameIndex] : ''
      const name = nameIndex >= 0 ? row[nameIndex] : ''
      const surname = surnameIndex >= 0 ? row[surnameIndex] : ''
      const fullName = fullNameFromSingleCell || `${name} ${surname}`.trim()
      const phone = phoneIndex >= 0 ? row[phoneIndex] : ''
      const email = emailIndex >= 0 ? row[emailIndex] : ''
      const optIn = optInIndex >= 0 ? row[optInIndex] : ''

      if (!fullName && !phone && !email) {
        continue
      }

      drafts.push(buildDraft(i + 1, fullName, phone, email, optIn))
    }
  } else {
    for (let i = 0; i < rows.length; i += 1) {
      const row = rows[i].map((cell) => String(cell ?? '').trim())
      const firstName = row[0] ?? ''
      const secondCell = row[1] ?? ''
      const thirdCell = row[2] ?? ''
      const fourthCell = row[3] ?? ''

      if (!firstName && !secondCell && !thirdCell && !fourthCell) {
        continue
      }

      const fullName = thirdCell ? `${firstName} ${secondCell}`.trim() : firstName
      const phone = thirdCell || secondCell
      const email = thirdCell ? fourthCell : row[2] ?? ''
      drafts.push(buildDraft(i + 1, fullName, phone, email, ''))
    }
  }

  if (drafts.length === 0) {
    throw new Error('Nessun record utile trovato nel file')
  }

  return drafts
}

const invalidRowsCount = computed(() => importRows.value.filter((row) => row.errors.length > 0).length)
const canSubmitImport = computed(() => importRows.value.length > 0 && invalidRowsCount.value === 0)

const triggerFilePicker = () => {
  importMessage.value = ''
  errorMessage.value = ''
  fileInput.value?.click()
}

const exportVolunteers = () => {
  const rows = volunteers.value.map((v) => ({
    'Nome e cognome': v.full_name,
    'Telefono': v.phone_e164,
    'Email': v.email ?? '',
    'WhatsApp opt-in': v.whatsapp_opt_in ? 'Si' : 'No',
    'Numero eventi': v.assignment_count,
    'Ore volontariato': v.volunteered_hours,
    'Ultimo evento': v.last_event_title ?? '',
    'Data ultimo evento': v.last_event_at ? new Date(v.last_event_at).toLocaleDateString('it-IT') : '',
    'Aggiunto il': new Date(v.created_at).toLocaleDateString('it-IT'),
  }))

  const worksheet = XLSX.utils.json_to_sheet(rows)
  const workbook = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(workbook, worksheet, 'Volontari')

  const date = new Date().toISOString().slice(0, 10)
  XLSX.writeFile(workbook, `volontari_lilt_${date}.xlsx`)
}

const onFileSelected = async (event: Event) => {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]

  if (!file) {
    return
  }

  try {
    importRows.value = await parseUploadedFile(file)
    importFileName.value = file.name
    isImportModalOpen.value = true
  } catch (error) {
    if (error instanceof Error) {
      errorMessage.value = error.message
    } else {
      errorMessage.value = 'Impossibile leggere il file selezionato'
    }
  } finally {
    target.value = ''
  }
}

const closeImportModal = () => {
  isImportModalOpen.value = false
  importRows.value = []
  importFileName.value = ''
}

const closeVolunteerModal = () => {
  isVolunteerModalOpen.value = false
  selectedVolunteerDetail.value = null
  volunteerDetailError.value = ''
  selectedGroupEventId.value = ''
}

const loadVolunteerDetail = async (volunteerId: string) => {
  isVolunteerDetailLoading.value = true
  volunteerDetailError.value = ''

  try {
    const response = await client.get<VolunteerDetailResponse>(`/volunteers/${volunteerId}/detail`)
    selectedVolunteerDetail.value = response.data
    selectedGroupEventId.value = firstAssignableGroupId(response.data.available_groups)
  } catch (error) {
    if (axios.isAxiosError(error)) {
      volunteerDetailError.value = error.response?.data?.detail ?? 'Impossibile caricare i dettagli del contatto'
    } else {
      volunteerDetailError.value = 'Impossibile caricare i dettagli del contatto'
    }
  } finally {
    isVolunteerDetailLoading.value = false
  }
}

const openVolunteerModal = async (volunteer: Volunteer) => {
  isVolunteerModalOpen.value = true
  selectedVolunteerDetail.value = null
  volunteerDetailError.value = ''
  selectedGroupEventId.value = ''
  await loadVolunteerDetail(volunteer.id)
}

const inviteVolunteerToEvent = async () => {
  const detail = selectedVolunteerDetail.value
  const selectedEvent = selectedAvailableGroup.value
  if (!detail || !selectedEvent || !selectedGroupEventId.value || !canAssignSelectedGroup.value) {
    return
  }

  isAssigningGroup.value = true
  volunteerDetailError.value = ''

  try {
    const invitationsResponse = await client.post<InvitationRead[]>(`/events/${selectedEvent.event_id}/invitations`, {
      volunteer_ids: [detail.volunteer.id],
    })
    const invitation = invitationsResponse.data.find((item) => item.volunteer_id === detail.volunteer.id)
    if (!invitation) {
      throw new Error('Invitation not returned')
    }

    const whatsappResponse = await client.post<WhatsAppMessagesResponse>('/whatsapp/messages', {
      event_id: selectedEvent.event_id,
      event_name: selectedEvent.title,
      kind: 'invitation',
      messages: [{
        to: detail.volunteer.phone_e164,
        message: fillInviteTemplate(DEFAULT_INVITE_TEMPLATE, detail.volunteer, selectedEvent, invitation.response_url),
        volunteer_id: detail.volunteer.id,
        recipient_name: detail.volunteer.full_name,
      }],
    })
    const sent = whatsappResponse.data.messages.some((message) => message.received)
    selectedVolunteerDetail.value = null
    await loadVolunteerDetail(detail.volunteer.id)
    if (!sent) {
      volunteerDetailError.value = 'Invito creato, ma WhatsApp non ha confermato l\'invio.'
    }
  } catch (error) {
    if (axios.isAxiosError(error)) {
      volunteerDetailError.value = error.response?.data?.detail ?? 'Impossibile inviare l\'invito per l\'evento selezionato'
    } else {
      volunteerDetailError.value = 'Impossibile inviare l\'invito per l\'evento selezionato'
    }
  } finally {
    isAssigningGroup.value = false
  }
}

const updateDraftField = (index: number, field: EditableField, value: string) => {
  const row = importRows.value[index]
  if (!row) {
    return
  }

  row[field] = field === 'phone_e164' ? normalizePhone(value) : value
  row.errors = rowErrors(row)
}

const updateDraftOptIn = (index: number, value: boolean) => {
  const row = importRows.value[index]
  if (!row) {
    return
  }
  row.whatsapp_opt_in = value
}

const removeDraft = (index: number) => {
  importRows.value.splice(index, 1)
}

const importVolunteers = async () => {
  if (!canSubmitImport.value) {
    return
  }

  isImportSubmitting.value = true
  errorMessage.value = ''

  try {
    const response = await client.post<VolunteerImportResult>('/volunteers/import', {
      volunteers: importRows.value.map((row) => ({
        full_name: row.full_name.trim(),
        phone_e164: row.phone_e164.trim(),
        email: row.email.trim() || null,
        whatsapp_opt_in: row.whatsapp_opt_in,
      })),
    })

    const createdCount = response.data.created.length
    const updatedCount = response.data.updated.length
    const skippedCount = response.data.skipped.length
    importMessage.value = `Import completato: ${createdCount} inseriti, ${updatedCount} aggiornati, ${skippedCount} saltati.`

    closeImportModal()
    await loadVolunteers()
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Errore durante l\'import dei volontari'
    } else {
      errorMessage.value = 'Errore durante l\'import dei volontari'
    }
  } finally {
    isImportSubmitting.value = false
  }
}

const resetContactForm = () => {
  contactForm.full_name = ''
  contactForm.phone = ''
  contactForm.email = ''
  contactForm.whatsapp_opt_in = true
}

const openAddContactForm = () => {
  editingContactId.value = null
  resetContactForm()
  errorMessage.value = ''
  successMessage.value = ''
  isAddContactFormVisible.value = true
}

const openEditContactForm = (volunteer: Volunteer) => {
  editingContactId.value = volunteer.id
  contactForm.full_name = volunteer.full_name
  contactForm.phone = volunteer.phone_e164
  contactForm.email = volunteer.email ?? ''
  contactForm.whatsapp_opt_in = volunteer.whatsapp_opt_in
  errorMessage.value = ''
  successMessage.value = ''
  isAddContactFormVisible.value = true
}

const closeContactForm = () => {
  editingContactId.value = null
  resetContactForm()
  isAddContactFormVisible.value = false
}

const submitContactForm = async () => {
  isContactSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const payload = {
      name: contactForm.full_name.trim(),
      phone: normalizePhone(contactForm.phone),
      email: contactForm.email.trim(),
      whatsapp_opt_in: contactForm.whatsapp_opt_in,
    }

    if (editingContactId.value) {
      await client.put<Volunteer>(`/volunteers/${editingContactId.value}`, payload)
      successMessage.value = 'Contatto aggiornato con successo.'
    } else {
      await client.post<Volunteer>('/volunteers', payload)
      successMessage.value = 'Contatto aggiunto con successo.'
    }

    closeContactForm()
    await loadVolunteers()
  } catch (error) {
    if (axios.isAxiosError(error)) {
      errorMessage.value = error.response?.data?.detail ?? 'Errore durante il salvataggio del contatto'
    } else {
      errorMessage.value = 'Errore durante il salvataggio del contatto'
    }
  } finally {
    isContactSubmitting.value = false
  }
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
    <div class="volunteers-main">
      <section class="list-card">
        <div class="section-header">
          <strong>Elenco contatti</strong>
          <div class="header-actions">
            <span class="muted">{{ isLoading ? 'Caricamento...' : `${volunteers.length} contatti` }}</span>
            <button class="secondary-button" type="button" @click="openAddContactForm">
              Aggiungi Contatto
            </button>
            <button type="button" class="import-button" @click="triggerFilePicker">
              Importa file
            </button>
            <button type="button" class="secondary-button" :disabled="volunteers.length === 0" @click="exportVolunteers">
              Esporta .xlsx
            </button>
          </div>
        </div>

        <input
          ref="fileInput"
          class="hidden-file-input"
          type="file"
          accept=".csv,.tsv,.xls,.xlsx"
          @change="onFileSelected"
        >

        <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>
        <p v-if="successMessage" class="success-text">{{ successMessage }}</p>
        <p v-if="importMessage" class="success-text">{{ importMessage }}</p>

        <form v-if="isAddContactFormVisible && !isEditingContact" class="auth-form" @submit.prevent="submitContactForm">
          <div class="form-title-row">
            <strong>{{ isEditingContact ? 'Modifica contatto' : 'Aggiungi contatto' }}</strong>
          </div>

          <label class="field">
            <span>Full name</span>
            <input v-model="contactForm.full_name" type="text" placeholder="Nome e cognome" required />
          </label>

          <label class="field">
            <span>Phone</span>
            <input v-model="contactForm.phone" type="text" placeholder="Numero WhatsApp" required />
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

          <div class="modal-actions preview-actions">
            <button type="button" class="ghost-button" @click="closeContactForm">Annulla</button>
            <button class="import-button" type="submit" :disabled="isContactSubmitting">
              {{ isContactSubmitting ? 'Salvataggio...' : isEditingContact ? 'Aggiorna contatto' : 'Salva contatto' }}
            </button>
          </div>
        </form>

        <div class="filter-bar volunteer-filter-bar">
          <div class="seg-tabs" role="tablist">
            <button
              v-for="tab in participationTabs"
              :key="tab.key"
              class="seg-tab"
              :class="{ active: participationFilter === tab.key }"
              type="button"
              role="tab"
              :aria-selected="participationFilter === tab.key"
              @click="participationFilter = tab.key"
            >
              {{ tab.label }}
              <span class="seg-count">{{ tab.count }}</span>
            </button>
          </div>

          <div class="filter-controls">
            <select v-model="whatsappFilter" class="filter-select" aria-label="Filtra per WhatsApp">
              <option value="all">Tutti WhatsApp</option>
              <option value="active">WhatsApp attivo</option>
              <option value="inactive">WhatsApp non attivo</option>
            </select>
            <div class="search-field">
              <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></svg>
              <input v-model="searchQuery" type="search" placeholder="Cerca volontari..." />
            </div>
          </div>
        </div>

        <div v-if="isLoading" class="empty-state">
          <p class="muted">Caricamento volontari...</p>
        </div>

        <div v-else-if="sortedFilteredVolunteers.length" class="volunteer-table">
          <div class="volunteer-thead">
            <button type="button" class="sort-head" @click="toggleVolunteerSort('full_name')">Volontario {{ volunteerSortIndicator('full_name') }}</button>
            <button type="button" class="sort-head" @click="toggleVolunteerSort('phone_e164')">Contatti {{ volunteerSortIndicator('phone_e164') }}</button>
            <button type="button" class="sort-head volunteer-col-center volunteer-col-events" @click="toggleVolunteerSort('assignment_count')">Eventi {{ volunteerSortIndicator('assignment_count') }}</button>
            <button type="button" class="sort-head volunteer-col-center volunteer-col-hours" @click="toggleVolunteerSort('volunteered_hours')">Ore {{ volunteerSortIndicator('volunteered_hours') }}</button>
            <button type="button" class="sort-head" @click="toggleVolunteerSort('last_event_at')">Ultimo evento {{ volunteerSortIndicator('last_event_at') }}</button>
            <button type="button" class="sort-head volunteer-col-state" @click="toggleVolunteerSort('whatsapp_opt_in')">WhatsApp {{ volunteerSortIndicator('whatsapp_opt_in') }}</button>
            <span class="volunteer-actions-head">Azioni</span>
          </div>

          <template v-for="volunteer in sortedFilteredVolunteers" :key="volunteer.id">
            <div
              class="volunteer-trow"
              role="button"
              tabindex="0"
              @click="openVolunteerModal(volunteer)"
              @keydown.enter="openVolunteerModal(volunteer)"
              @keydown.space.prevent="openVolunteerModal(volunteer)"
            >
              <span class="volunteer-identity">
                <strong>{{ volunteer.full_name }}</strong>
                <span class="muted text-xs">Inserito {{ formatDate(volunteer.created_at) }}</span>
              </span>
              <span class="volunteer-contact">
                {{ volunteer.phone_e164 }}
                <span class="muted text-xs">{{ volunteer.email || 'Email non disponibile' }}</span>
              </span>
              <span class="volunteer-col-center volunteer-col-events">{{ volunteer.assignment_count }}</span>
              <span class="volunteer-col-center volunteer-col-hours">{{ formatHours(volunteer.volunteered_hours) }}</span>
              <span class="volunteer-last-event">
                {{ volunteer.last_event_title || 'Nessun evento' }}
                <span v-if="volunteer.last_event_at" class="muted text-xs">{{ formatDate(volunteer.last_event_at) }}</span>
              </span>
              <span class="volunteer-col-state">
                <span class="pill" :class="volunteer.whatsapp_opt_in ? 'pill--success' : 'pill--danger'">
                  {{ volunteer.whatsapp_opt_in ? 'Attivo' : 'Non attivo' }}
                </span>
              </span>
              <span class="volunteer-actions">
                <button
                  type="button"
                  class="secondary-button"
                  @click.stop="openEditContactForm(volunteer)"
                  @keydown.enter.stop
                  @keydown.space.stop
                >
                  Modifica
                </button>
              </span>
            </div>

            <form
              v-if="editingContactId === volunteer.id"
              class="auth-form inline-contact-form"
              @submit.prevent="submitContactForm"
            >
              <div class="form-title-row">
                <strong>Modifica contatto</strong>
              </div>

              <label class="field">
                <span>Full name</span>
                <input v-model="contactForm.full_name" type="text" placeholder="Nome e cognome" required />
              </label>

              <label class="field">
                <span>Phone</span>
                <input v-model="contactForm.phone" type="text" placeholder="Numero WhatsApp" required />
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

              <div class="modal-actions preview-actions">
                <button type="button" class="ghost-button" @click="closeContactForm">Annulla</button>
                <button class="import-button" type="submit" :disabled="isContactSubmitting">
                  {{ isContactSubmitting ? 'Salvataggio...' : 'Aggiorna contatto' }}
                </button>
              </div>
            </form>
          </template>
        </div>

        <div v-else class="empty-state">
          <p class="muted">Nessun volontario corrisponde ai filtri selezionati.</p>
          <button v-if="hasActiveFilters" class="secondary-button" type="button" @click="clearFilters">
            Azzera filtri
          </button>
        </div>
      </section>
    </div>

    <div v-if="isVolunteerModalOpen" class="modal-backdrop" role="dialog" aria-modal="true">
      <div class="modal-sheet contact-modal">
        <div class="modal-head">
          <div>
            <strong>Dettaglio contatto</strong>
            <p v-if="selectedVolunteerDetail" class="muted">{{ selectedVolunteerDetail.volunteer.full_name }}</p>
          </div>
          <button type="button" class="modal-close" @click="closeVolunteerModal" aria-label="Chiudi">×</button>
        </div>

        <div class="contact-body">
          <p v-if="isVolunteerDetailLoading" class="muted">Caricamento dettagli...</p>
          <p v-else-if="volunteerDetailError" class="error-text">{{ volunteerDetailError }}</p>

          <template v-else-if="selectedVolunteerDetail">
            <section class="contact-card">
              <p><strong>Telefono:</strong> {{ selectedVolunteerDetail.volunteer.phone_e164 }}</p>
              <p><strong>Email:</strong> {{ selectedVolunteerDetail.volunteer.email || 'Non disponibile' }}</p>
              <p>
                <strong>WhatsApp:</strong>
                {{ selectedVolunteerDetail.volunteer.whatsapp_opt_in ? 'Attivo' : 'Non attivo' }}
              </p>
            </section>

            <section class="contact-card">
              <div class="section-header">
                <strong>Eventi associati</strong>
                <span class="muted">{{ selectedVolunteerDetail.associated_groups.length }}</span>
              </div>

              <ul v-if="selectedVolunteerDetail.associated_groups.length > 0" class="group-list">
                <li v-for="group in selectedVolunteerDetail.associated_groups" :key="group.event_id">
                  <div>
                    <strong>{{ group.title }}</strong>
                    <p class="muted">{{ group.location }} • {{ formatDateTime(group.starts_at) }}</p>
                  </div>
                  <span
                    v-if="group.participation_status"
                    class="pill"
                    :class="participationStatusMeta(group.participation_status).className"
                  >
                    {{ participationStatusMeta(group.participation_status).label }}
                  </span>
                </li>
              </ul>
              <p v-else class="muted">Nessun evento associato.</p>
            </section>

            <section class="contact-card">
              <strong>Invita a un evento</strong>
              <div class="assign-row">
                <select
                  v-model="selectedGroupEventId"
                  :disabled="selectedVolunteerDetail.available_groups.length === 0 || isAssigningGroup"
                >
                  <option value="" disabled>Seleziona evento</option>
                  <option
                    v-for="group in selectedVolunteerDetail.available_groups"
                    :key="group.event_id"
                    :value="group.event_id"
                    :disabled="!isGroupAssignable(group)"
                  >
                    {{ groupOptionLabel(group) }}
                  </option>
                </select>
                <button
                  type="button"
                  class="import-button"
                  :disabled="!canAssignSelectedGroup"
                  @click="inviteVolunteerToEvent"
                >
                  {{ isAssigningGroup ? 'Invio...' : 'Invita a evento' }}
                </button>
              </div>
              <p v-if="selectedVolunteerDetail.available_groups.length === 0" class="muted">
                Non ci sono eventi disponibili per questo contatto.
              </p>
            </section>
          </template>
        </div>
      </div>
    </div>

    <div v-if="isImportModalOpen" class="modal-backdrop" role="dialog" aria-modal="true">
      <div class="modal-sheet preview-modal">
        <div class="modal-head">
          <div>
            <strong>Anteprima import volontari</strong>
            <p class="muted">File: {{ importFileName }}</p>
          </div>
          <button type="button" class="modal-close" @click="closeImportModal" aria-label="Chiudi">×</button>
        </div>

        <div class="preview-body">
          <p class="muted">
            Righe rilevate: {{ importRows.length }}
            <span v-if="invalidRowsCount > 0">• Da correggere: {{ invalidRowsCount }}</span>
          </p>

          <div class="preview-table-wrap">
            <table class="preview-table">
              <thead>
                <tr>
                  <th>Riga</th>
                  <th>Nome e cognome</th>
                  <th>Telefono</th>
                  <th>Email</th>
                  <th>Opt-in WhatsApp</th>
                  <th>Azioni</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, index) in importRows" :key="row.rowId" :class="{ 'row-invalid': row.errors.length > 0 }">
                  <td>#{{ row.sourceRow }}</td>
                  <td>
                    <input
                      class="cell-input"
                      :value="row.full_name"
                      @input="updateDraftField(index, 'full_name', ($event.target as HTMLInputElement).value)"
                    >
                    <p v-if="row.errors.length > 0" class="row-error">{{ row.errors.join(' · ') }}</p>
                  </td>
                  <td>
                    <input
                      class="cell-input"
                      :value="row.phone_e164"
                      @input="updateDraftField(index, 'phone_e164', ($event.target as HTMLInputElement).value)"
                    >
                  </td>
                  <td>
                    <input
                      class="cell-input"
                      :value="row.email"
                      @input="updateDraftField(index, 'email', ($event.target as HTMLInputElement).value)"
                    >
                  </td>
                  <td>
                    <label class="check-inline">
                      <input
                        type="checkbox"
                        :checked="row.whatsapp_opt_in"
                        @change="updateDraftOptIn(index, ($event.target as HTMLInputElement).checked)"
                      >
                      <span>{{ row.whatsapp_opt_in ? 'Si' : 'No' }}</span>
                    </label>
                  </td>
                  <td>
                    <button type="button" class="link-danger" @click="removeDraft(index)">Rimuovi</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="modal-actions preview-actions">
            <button type="button" class="ghost-button" @click="closeImportModal">Annulla</button>
            <button
              type="button"
              class="import-button"
              :disabled="!canSubmitImport || isImportSubmitting"
              @click="importVolunteers"
            >
              {{ isImportSubmitting ? 'Import in corso...' : 'Conferma e salva' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </StaffShell>
</template>

<style scoped>
.volunteers-main {
  display: grid;
  gap: 1rem;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}

.import-button,
.ghost-button {
  border-radius: 8px;
  padding: 0.42rem 0.72rem;
  border: 1px solid var(--line-strong);
  background: var(--paper);
  color: var(--ink);
  cursor: pointer;
}

.import-button {
  border-color: var(--accent);
  background: var(--accent);
  color: #fff;
}

.import-button:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.hidden-file-input {
  display: none;
}

.success-text {
  color: var(--success);
  font-size: 0.85rem;
  margin-top: 0.5rem;
}

.form-title-row {
  font-size: 0.9rem;
  color: var(--ink);
}

.inline-contact-form {
  margin: 0;
  padding: 0.9rem 1rem 1rem;
  border-bottom: 1px solid var(--line);
  background: var(--surface);
}

.volunteer-filter-bar {
  margin-top: 1rem;
}

.volunteer-table {
  margin-top: 0.85rem;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--container);
  overflow: hidden;
}

.volunteer-thead,
.volunteer-trow {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 1.35fr) 70px 70px minmax(0, 1.15fr) 120px 96px;
  align-items: center;
  gap: 0.75rem;
  padding: 0.65rem 1rem;
  text-align: left;
}

.volunteer-thead {
  background: var(--surface-strong);
  border-bottom: 1px solid var(--line);
  color: var(--muted);
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.volunteer-trow {
  width: 100%;
  border: 0;
  border-bottom: 1px solid var(--line);
  background: transparent;
  cursor: pointer;
  font: inherit;
  transition: background-color 0.12s var(--ease);
}

.volunteer-trow:last-child {
  border-bottom: 0;
}

.volunteer-trow:hover {
  background: var(--surface-hover);
}

.volunteer-identity,
.volunteer-contact,
.volunteer-last-event {
  display: flex;
  flex-direction: column;
  gap: 0.08rem;
  min-width: 0;
  color: var(--ink-soft);
  font-size: 0.85rem;
}

.volunteer-identity strong,
.volunteer-contact,
.volunteer-last-event {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.volunteer-identity strong {
  color: var(--ink);
  font-size: 0.88rem;
  font-weight: 550;
}

.volunteer-col-center {
  text-align: center;
  font-size: 0.85rem;
  font-variant-numeric: tabular-nums;
}

.volunteer-col-state {
  display: flex;
  justify-content: flex-end;
}

.volunteer-actions-head,
.volunteer-actions {
  display: flex;
  justify-content: flex-end;
}

.volunteer-actions .secondary-button {
  padding: 0.32rem 0.58rem;
  font-size: 0.78rem;
}

.preview-modal {
  width: min(100%, 1120px);
}

.preview-body {
  padding: 1rem 1.25rem 1.25rem;
  display: grid;
  gap: 0.85rem;
}

.preview-table-wrap {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow: auto;
  max-height: 60vh;
}

.preview-table {
  width: 100%;
  border-collapse: collapse;
  min-width: 880px;
}

.preview-table th,
.preview-table td {
  border-bottom: 1px solid var(--line);
  padding: 0.55rem;
  text-align: left;
  vertical-align: top;
  font-size: 0.84rem;
}

.preview-table th {
  position: sticky;
  top: 0;
  background: var(--surface-strong);
  z-index: 1;
}

.row-invalid {
  background: rgba(226, 51, 59, 0.05);
}

.cell-input {
  width: 100%;
  min-width: 150px;
  border: 1px solid var(--line-strong);
  border-radius: 6px;
  padding: 0.35rem 0.45rem;
}

.check-inline {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.row-error {
  margin-top: 0.22rem;
  color: var(--accent);
  font-size: 0.76rem;
}

.link-danger {
  border: none;
  background: transparent;
  color: var(--accent);
  cursor: pointer;
  padding: 0;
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

.preview-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.6rem;
}

.volunteer-row {
  cursor: pointer;
}

.volunteer-row:hover {
  background: var(--surface-hover);
}

.contact-modal {
  width: min(100%, 860px);
}

.contact-body {
  padding: 1rem 1.25rem 1.25rem;
  display: grid;
  gap: 0.85rem;
}

.contact-card {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 0.8rem;
  display: grid;
  gap: 0.45rem;
}

.group-list {
  list-style: none;
  margin: 0.6rem 0 0;
  padding: 0;
  display: grid;
  gap: 0.45rem;
}

.group-list li {
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  padding: 0.55rem;
  display: flex;
  justify-content: space-between;
  gap: 0.6rem;
}

.assign-row {
  margin-top: 0.5rem;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 0.55rem;
}

.assign-row select {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  padding: 0.45rem 0.55rem;
}

@media (max-width: 840px) {
  .assign-row {
    grid-template-columns: 1fr;
  }

  .volunteer-thead {
    display: none;
  }

  .volunteer-trow {
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas:
      'identity state'
      'contact contact'
      'events hours'
      'last last'
      'actions actions';
    row-gap: 0.4rem;
  }

  .volunteer-identity {
    grid-area: identity;
  }

  .volunteer-contact {
    grid-area: contact;
  }

  .volunteer-col-state {
    grid-area: state;
  }

  .volunteer-col-events {
    grid-area: events;
  }

  .volunteer-col-hours {
    grid-area: hours;
  }

  .volunteer-col-center {
    display: inline;
    text-align: left;
    color: var(--muted);
  }

  .volunteer-col-events::before {
    content: 'Eventi: ';
  }

  .volunteer-col-hours::before {
    content: 'Ore: ';
  }

  .volunteer-last-event {
    grid-area: last;
  }

  .volunteer-actions {
    grid-area: actions;
    justify-content: flex-start;
  }
}
</style>
