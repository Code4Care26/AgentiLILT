<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, ref } from 'vue'
import * as XLSX from 'xlsx'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'

type ProgramTab = 'week' | 'month'
type DayPeriod = 'morning' | 'afternoon'

type EventRead = {
  id: string
  title: string
  location: string
  starts_at: string
  ends_at: string
  status: string
}

type Volunteer = {
  id: string
  full_name: string
}

type FinalVolunteer = {
  id: string
  event_id: string
  volunteer_id: string
}

type ScheduleEvent = EventRead & {
  volunteers: Volunteer[]
}

type WeekDay = {
  key: string
  label: string
  shortLabel: string
  date: Date
}

const activeTab = ref<ProgramTab>('week')
const events = ref<EventRead[]>([])
const volunteers = ref<Volunteer[]>([])
const finalVolunteersByEventId = ref<Record<string, FinalVolunteer[]>>({})
const isLoading = ref(false)
const errorMessage = ref('')

const programTabs: Array<{ id: ProgramTab; label: string }> = [
  { id: 'week', label: 'Settimana' },
  { id: 'month', label: 'Mese' },
]

const startOfCurrentWeek = () => {
  const date = new Date()
  date.setHours(0, 0, 0, 0)
  const day = date.getDay() || 7
  date.setDate(date.getDate() - day + 1)
  return date
}

const formatDateKey = (date: Date) => {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const weekStart = startOfCurrentWeek()

const weekDays = computed<WeekDay[]>(() => {
  const formatter = new Intl.DateTimeFormat('it-IT', { weekday: 'long' })
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(weekStart)
    date.setDate(weekStart.getDate() + index)
    const label = formatter.format(date)
    return {
      key: formatDateKey(date),
      label: label.charAt(0).toUpperCase() + label.slice(1),
      shortLabel: date.toLocaleDateString('it-IT', { day: '2-digit', month: '2-digit' }),
      date,
    }
  })
})

const weekEnd = computed(() => {
  const end = new Date(weekStart)
  end.setDate(weekStart.getDate() + 7)
  return end
})

const volunteerById = computed(() => new Map(volunteers.value.map((volunteer) => [volunteer.id, volunteer])))

const weekEvents = computed<ScheduleEvent[]>(() =>
  events.value
    .filter((event) => {
      const startsAt = new Date(event.starts_at)
      return startsAt >= weekStart && startsAt < weekEnd.value
    })
    .map((event) => ({
      ...event,
      volunteers: (finalVolunteersByEventId.value[event.id] ?? [])
        .map((finalVolunteer) => volunteerById.value.get(finalVolunteer.volunteer_id))
        .filter((volunteer): volunteer is Volunteer => volunteer !== undefined),
    }))
    .sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime()),
)

const eventsFor = (day: WeekDay, period: DayPeriod) =>
  weekEvents.value.filter((event) => {
    const startsAt = new Date(event.starts_at)
    const isSameDay = formatDateKey(startsAt) === day.key
    const eventPeriod: DayPeriod = startsAt.getHours() < 12 ? 'morning' : 'afternoon'
    return isSameDay && eventPeriod === period
  })

const formatTime = (value: string) =>
  new Date(value).toLocaleTimeString('it-IT', { hour: '2-digit', minute: '2-digit', hour12: false })

const formatEventForExport = (event: ScheduleEvent) => (
  `${event.title}\n${formatTime(event.starts_at)} - ${formatTime(event.ends_at)}\n${event.location}`
)

const formatVolunteersForExport = (event: ScheduleEvent) => (
  event.volunteers.map((volunteer) => volunteer.full_name).join('\n')
)

const downloadWeeklyExcel = () => {
  const rows = weekDays.value.map((day) => {
    const morningEvents = eventsFor(day, 'morning')
    const afternoonEvents = eventsFor(day, 'afternoon')

    return [
      `${day.label} ${day.shortLabel}`,
      morningEvents.map(formatEventForExport).join('\n\n'),
      morningEvents.map(formatVolunteersForExport).filter(Boolean).join('\n\n'),
      afternoonEvents.map(formatEventForExport).join('\n\n'),
      afternoonEvents.map(formatVolunteersForExport).filter(Boolean).join('\n\n'),
    ]
  })

  const worksheet = XLSX.utils.aoa_to_sheet([
    ['Giorno', 'Mattina', '', 'Pomeriggio', ''],
    ['', 'Eventi', 'Volontario', 'Eventi', 'Volontario'],
    ...rows,
  ])
  worksheet['!merges'] = [
    { s: { r: 0, c: 0 }, e: { r: 1, c: 0 } },
    { s: { r: 0, c: 1 }, e: { r: 0, c: 2 } },
    { s: { r: 0, c: 3 }, e: { r: 0, c: 4 } },
  ]
  worksheet['!cols'] = [
    { wch: 20 },
    { wch: 34 },
    { wch: 28 },
    { wch: 34 },
    { wch: 28 },
  ]

  const workbook = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(workbook, worksheet, 'Settimana')
  XLSX.writeFile(workbook, `programma-settimana-${formatDateKey(weekStart)}.xlsx`)
}

const readErrorMessage = (error: unknown, fallback: string) => {
  if (axios.isAxiosError(error)) {
    return error.response?.data?.detail ?? fallback
  }
  return fallback
}

const loadProgram = async () => {
  isLoading.value = true
  errorMessage.value = ''

  try {
    const [eventsResponse, volunteersResponse] = await Promise.all([
      client.get<EventRead[]>('/events'),
      client.get<Volunteer[]>('/volunteers'),
    ])
    events.value = eventsResponse.data
    volunteers.value = volunteersResponse.data

    const currentWeekEvents = eventsResponse.data.filter((event) => {
      const startsAt = new Date(event.starts_at)
      return startsAt >= weekStart && startsAt < weekEnd.value
    })
    const finalVolunteerResponses = await Promise.all(
      currentWeekEvents.map((event) => client.get<FinalVolunteer[]>(`/events/${event.id}/final-volunteers`)),
    )
    finalVolunteersByEventId.value = Object.fromEntries(
      currentWeekEvents.map((event, index) => [event.id, finalVolunteerResponses[index].data]),
    )
  } catch (error) {
    errorMessage.value = readErrorMessage(error, 'Impossibile caricare il programma')
  } finally {
    isLoading.value = false
  }
}

onMounted(() => {
  void loadProgram()
})
</script>

<template>
  <StaffShell title="Programma" subtitle="Pianificazione operativa degli eventi.">
    <div class="program-tabs" role="tablist" aria-label="Programma">
      <button
        v-for="tab in programTabs"
        :key="tab.id"
        class="program-tab"
        :class="{ active: activeTab === tab.id }"
        type="button"
        role="tab"
        :aria-selected="activeTab === tab.id"
        @click="activeTab = tab.id"
      >
        {{ tab.label }}
      </button>
    </div>

    <template v-if="activeTab === 'week'">
      <p v-if="errorMessage" class="alert alert--error program-alert">
        <span class="alert-icon">!</span>
        <span>{{ errorMessage }}</span>
      </p>

      <div v-if="isLoading" class="list-card empty-panel">
        <strong>Caricamento programma...</strong>
      </div>

      <template v-else>
        <div class="program-week-toolbar">
          <button class="secondary-button" type="button" @click="downloadWeeklyExcel">
            Scarica Excel
          </button>
        </div>

        <div class="program-table-wrap">
          <table class="program-table">
          <thead>
            <tr>
              <th rowspan="2" class="program-day-head">Giorno</th>
              <th colspan="2">Mattina</th>
              <th colspan="2">Pomeriggio</th>
            </tr>
            <tr>
              <th>Eventi</th>
              <th>Volontario</th>
              <th>Eventi</th>
              <th>Volontario</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="day in weekDays" :key="day.key">
              <th class="program-day-cell" scope="row">
                <span>{{ day.label }}</span>
                <small>{{ day.shortLabel }}</small>
              </th>

              <td class="program-slot-cell">
                <div v-for="event in eventsFor(day, 'morning')" :key="event.id" class="program-event">
                  <strong>{{ event.title }}</strong>
                  <span>{{ formatTime(event.starts_at) }} - {{ formatTime(event.ends_at) }}</span>
                  <span>{{ event.location }}</span>
                </div>
              </td>
              <td class="program-slot-cell">
                <div v-for="event in eventsFor(day, 'morning')" :key="event.id" class="program-volunteers">
                  <span v-for="volunteer in event.volunteers" :key="volunteer.id">{{ volunteer.full_name }}</span>
                </div>
              </td>

              <td class="program-slot-cell">
                <div v-for="event in eventsFor(day, 'afternoon')" :key="event.id" class="program-event">
                  <strong>{{ event.title }}</strong>
                  <span>{{ formatTime(event.starts_at) }} - {{ formatTime(event.ends_at) }}</span>
                  <span>{{ event.location }}</span>
                </div>
              </td>
              <td class="program-slot-cell">
                <div v-for="event in eventsFor(day, 'afternoon')" :key="event.id" class="program-volunteers">
                  <span v-for="volunteer in event.volunteers" :key="volunteer.id">{{ volunteer.full_name }}</span>
                </div>
              </td>
            </tr>
          </tbody>
          </table>
        </div>
      </template>
    </template>
    <template v-else></template>
  </StaffShell>
</template>

<style scoped>
.program-tabs {
  display: inline-flex;
  align-items: center;
  gap: 0.15rem;
  padding: 0.2rem;
  margin-bottom: 1rem;
  background: var(--surface-strong);
  border: 1px solid var(--line);
  border-radius: var(--radius);
}

.program-tab {
  border: 0;
  border-radius: var(--radius-sm);
  padding: 0.36rem 0.75rem;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  font-size: 0.84rem;
  font-weight: 500;
}

.program-tab.active {
  background: var(--paper);
  color: var(--ink);
  box-shadow: var(--shadow-sm);
}

.program-alert {
  margin-bottom: 1rem;
}

.program-week-toolbar {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 0.75rem;
}

.program-table-wrap {
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--container);
}

.program-table {
  width: 100%;
  min-width: 920px;
  border-collapse: collapse;
  table-layout: fixed;
}

.program-table th,
.program-table td {
  border-bottom: 1px solid var(--line);
  border-right: 1px solid var(--line);
  padding: 0.75rem;
  text-align: left;
  vertical-align: top;
}

.program-table th:last-child,
.program-table td:last-child {
  border-right: 0;
}

.program-table tbody tr:last-child th,
.program-table tbody tr:last-child td {
  border-bottom: 0;
}

.program-table thead th {
  background: var(--surface-strong);
  color: var(--ink);
  font-size: 0.78rem;
  font-weight: 650;
  text-transform: uppercase;
}

.program-day-head,
.program-day-cell {
  width: 150px;
}

.program-day-cell {
  background: var(--surface);
}

.program-day-cell span,
.program-day-cell small,
.program-event span,
.program-volunteers span {
  display: block;
}

.program-day-cell small,
.program-event span {
  margin-top: 0.18rem;
  color: var(--muted);
  font-size: 0.78rem;
  font-weight: 400;
}

.program-slot-cell {
  min-height: 5rem;
}

.program-event,
.program-volunteers {
  padding: 0.45rem 0;
}

.program-event + .program-event,
.program-volunteers + .program-volunteers {
  border-top: 1px solid var(--line);
}

.program-event strong,
.program-volunteers strong {
  display: block;
  margin-bottom: 0.18rem;
  font-size: 0.86rem;
}

.program-volunteers span {
  color: var(--ink-soft);
  font-size: 0.82rem;
}
</style>