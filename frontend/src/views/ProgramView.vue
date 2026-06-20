<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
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

type MonthCell = {
  key: string
  date: Date
  dayNumber: number
  isCurrentMonth: boolean
  isToday: boolean
}

type MonthOption = {
  value: string
  label: string
}

const activeTab = ref<ProgramTab>('week')
const events = ref<EventRead[]>([])
const volunteers = ref<Volunteer[]>([])
const finalVolunteersByEventId = ref<Record<string, FinalVolunteer[]>>({})
const isLoading = ref(false)
const errorMessage = ref('')
const selectedMonthEventId = ref<string | null>(null)
const selectedEvent = ref<EventRead | null>(null)
const router = useRouter()

const statusLabelMap: Record<string, string> = {
  draft: 'Bozza',
  open: 'Aperto',
  closed: 'Chiuso',
  completed: 'Completato',
}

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

const startOfMonth = (date: Date) => {
  const monthDate = new Date(date)
  monthDate.setHours(0, 0, 0, 0)
  monthDate.setDate(1)
  return monthDate
}

const startOfWeek = (date: Date) => {
  const weekDate = new Date(date)
  weekDate.setHours(0, 0, 0, 0)
  const day = weekDate.getDay() || 7
  weekDate.setDate(weekDate.getDate() - day + 1)
  return weekDate
}

const formatDateKey = (date: Date) => {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const weekStart = ref(startOfCurrentWeek())
const monthCursor = ref(startOfMonth(new Date()))

const weekDays = computed<WeekDay[]>(() => {
  const formatter = new Intl.DateTimeFormat('it-IT', { weekday: 'long' })
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(weekStart.value)
    date.setDate(weekStart.value.getDate() + index)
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
  const end = new Date(weekStart.value)
  end.setDate(weekStart.value.getDate() + 7)
  return end
})

const todayKey = formatDateKey(new Date())

const monthLabel = computed(() =>
  monthCursor.value.toLocaleDateString('it-IT', { month: 'long', year: 'numeric' }),
)

const monthPickerValue = computed(() => {
  const year = monthCursor.value.getFullYear()
  const month = String(monthCursor.value.getMonth() + 1).padStart(2, '0')
  return `${year}-${month}`
})

const monthOptions = computed<MonthOption[]>(() => {
  const start = new Date(monthCursor.value)
  start.setMonth(start.getMonth() - 24)
  const formatter = new Intl.DateTimeFormat('it-IT', { month: 'long', year: 'numeric' })

  return Array.from({ length: 49 }, (_, index) => {
    const date = new Date(start)
    date.setMonth(start.getMonth() + index)
    const year = date.getFullYear()
    const month = String(date.getMonth() + 1).padStart(2, '0')
    const value = `${year}-${month}`
    const label = formatter.format(date)
    return {
      value,
      label: label.charAt(0).toUpperCase() + label.slice(1),
    }
  })
})

const weekLabel = computed(() => {
  const end = new Date(weekStart.value)
  end.setDate(end.getDate() + 6)
  return `${weekStart.value.toLocaleDateString('it-IT', {
    day: '2-digit',
    month: 'short',
  })} - ${end.toLocaleDateString('it-IT', { day: '2-digit', month: 'short', year: 'numeric' })}`
})

const monthCells = computed<MonthCell[]>(() => {
  const firstDayOfMonth = startOfMonth(monthCursor.value)
  const gridStart = startOfWeek(firstDayOfMonth)
  const currentMonth = monthCursor.value.getMonth()

  return Array.from({ length: 42 }, (_, index) => {
    const date = new Date(gridStart)
    date.setDate(gridStart.getDate() + index)
    const key = formatDateKey(date)
    return {
      key,
      date,
      dayNumber: date.getDate(),
      isCurrentMonth: date.getMonth() === currentMonth,
      isToday: key === todayKey,
    }
  })
})

const volunteerById = computed(() => new Map(volunteers.value.map((volunteer) => [volunteer.id, volunteer])))

const weekEvents = computed<ScheduleEvent[]>(() =>
  events.value
    .filter((event) => {
      const startsAt = new Date(event.starts_at)
      return startsAt >= weekStart.value && startsAt < weekEnd.value
    })
    .map((event) => ({
      ...event,
      volunteers: (finalVolunteersByEventId.value[event.id] ?? [])
        .map((finalVolunteer) => volunteerById.value.get(finalVolunteer.volunteer_id))
        .filter((volunteer): volunteer is Volunteer => volunteer !== undefined),
    }))
    .sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime()),
)

const monthEventsByDay = computed<Record<string, EventRead[]>>(() => {
  const map: Record<string, EventRead[]> = {}
  const start = monthCells.value[0]?.date
  const end = monthCells.value[monthCells.value.length - 1]?.date

  if (!start || !end) return map

  const rangeEnd = new Date(end)
  rangeEnd.setDate(rangeEnd.getDate() + 1)

  events.value
    .filter((event) => {
      const startsAt = new Date(event.starts_at)
      return startsAt >= start && startsAt < rangeEnd
    })
    .sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime())
    .forEach((event) => {
      const key = formatDateKey(new Date(event.starts_at))
      if (!map[key]) map[key] = []
      map[key].push(event)
    })

  return map
})

const hasFinalVolunteers = (eventId: string) => Object.prototype.hasOwnProperty.call(finalVolunteersByEventId.value, eventId)

const loadFinalVolunteersForWeek = async () => {
  const currentWeekEventIds = events.value
    .filter((event) => {
      const startsAt = new Date(event.starts_at)
      return startsAt >= weekStart.value && startsAt < weekEnd.value
    })
    .map((event) => event.id)

  const missingEventIds = currentWeekEventIds.filter((eventId) => !hasFinalVolunteers(eventId))

  if (!missingEventIds.length) return

  const responses = await Promise.all(
    missingEventIds.map((eventId) => client.get<FinalVolunteer[]>(`/events/${eventId}/final-volunteers`)),
  )

  const loadedMap = Object.fromEntries(
    missingEventIds.map((eventId, index) => [eventId, responses[index].data]),
  )
  finalVolunteersByEventId.value = {
    ...finalVolunteersByEventId.value,
    ...loadedMap,
  }
}

const shiftWeek = async (amount: number) => {
  const updated = new Date(weekStart.value)
  updated.setDate(updated.getDate() + amount * 7)
  weekStart.value = startOfWeek(updated)
  monthCursor.value = startOfMonth(updated)
  try {
    await loadFinalVolunteersForWeek()
  } catch {
    errorMessage.value = 'Impossibile caricare i volontari del periodo selezionato'
  }
}

const shiftMonth = (amount: number) => {
  const updated = new Date(monthCursor.value)
  updated.setMonth(updated.getMonth() + amount)
  monthCursor.value = startOfMonth(updated)
}

const selectMonth = (value: string) => {
  const [yearText, monthText] = value.split('-')
  const year = Number(yearText)
  const month = Number(monthText)
  if (Number.isNaN(year) || Number.isNaN(month)) return

  const updated = new Date(monthCursor.value)
  updated.setFullYear(year)
  updated.setMonth(month - 1)
  updated.setDate(1)
  monthCursor.value = startOfMonth(updated)
}

const onWeekWheel = (event: WheelEvent) => {
  if (event.deltaY === 0) return
  void shiftWeek(event.deltaY > 0 ? 1 : -1)
}

const formatMonthEventTime = (value: string) =>
  new Date(value).toLocaleTimeString('it-IT', { hour: '2-digit', minute: '2-digit', hour12: false })

const formatMonthEventDate = (value: string) =>
  new Date(value).toLocaleDateString('it-IT', {
    weekday: 'long',
    day: '2-digit',
    month: 'long',
    year: 'numeric',
  })

const selectMonthEvent = (eventId: string) => {
  selectedMonthEventId.value = eventId
  const event = events.value.find((item) => item.id === eventId) ?? null
  selectedEvent.value = event
}

const openEventModal = (event: EventRead) => {
  selectedEvent.value = event
}

const closeEventModal = () => {
  selectedEvent.value = null
}

const openSelectedEventDetails = async () => {
  if (!selectedEvent.value) return
  await router.push(`/events/${selectedEvent.value.id}`)
}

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
  XLSX.writeFile(workbook, `programma-settimana-${formatDateKey(weekStart.value)}.xlsx`)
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
    if (eventsResponse.data.length > 0) {
      selectedMonthEventId.value = eventsResponse.data[0].id
    }
    await loadFinalVolunteersForWeek()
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
          <div class="program-nav" @wheel.prevent="onWeekWheel">
            <button class="secondary-button" type="button" @click="void shiftWeek(-1)">Settimana prec.</button>
            <strong>{{ weekLabel }}</strong>
            <button class="secondary-button" type="button" @click="void shiftWeek(1)">Settimana succ.</button>
          </div>
          <button class="secondary-button" type="button" @click="downloadWeeklyExcel">Scarica Excel</button>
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
                  <button class="program-event-button" type="button" @click="openEventModal(event)">
                    <strong>{{ event.title }}</strong>
                    <span>{{ formatTime(event.starts_at) }} - {{ formatTime(event.ends_at) }}</span>
                    <span>{{ event.location }}</span>
                  </button>
                </div>
              </td>
              <td class="program-slot-cell">
                <div v-for="event in eventsFor(day, 'morning')" :key="event.id" class="program-volunteers">
                  <span v-for="volunteer in event.volunteers" :key="volunteer.id">{{ volunteer.full_name }}</span>
                </div>
              </td>

              <td class="program-slot-cell">
                <div v-for="event in eventsFor(day, 'afternoon')" :key="event.id" class="program-event">
                  <button class="program-event-button" type="button" @click="openEventModal(event)">
                    <strong>{{ event.title }}</strong>
                    <span>{{ formatTime(event.starts_at) }} - {{ formatTime(event.ends_at) }}</span>
                    <span>{{ event.location }}</span>
                  </button>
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
    <template v-else>
      <div class="program-month-toolbar">
        <div class="program-nav">
          <button class="secondary-button" type="button" @click="shiftMonth(-1)">Mese prec.</button>
          <strong class="program-month-label">{{ monthLabel }}</strong>
          <button class="secondary-button" type="button" @click="shiftMonth(1)">Mese succ.</button>
        </div>
        <label class="program-month-picker-label" for="program-month-picker">Selettore mese</label>
        <select
          id="program-month-picker"
          class="program-month-picker"
          :value="monthPickerValue"
          @change="selectMonth(($event.target as HTMLSelectElement).value)"
        >
          <option v-for="option in monthOptions" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
      </div>

      <div class="program-month-calendar">
        <header class="program-month-head">
          <span>Lun</span>
          <span>Mar</span>
          <span>Mer</span>
          <span>Gio</span>
          <span>Ven</span>
          <span>Sab</span>
          <span>Dom</span>
        </header>

        <div class="program-month-grid">
          <article
            v-for="cell in monthCells"
            :key="cell.key"
            class="program-month-cell"
            :class="{
              'is-outside': !cell.isCurrentMonth,
              'is-today': cell.isToday,
            }"
          >
            <div class="program-month-cell-head">
              <span>{{ cell.dayNumber }}</span>
            </div>

            <div class="program-month-events">
              <div
                v-for="event in monthEventsByDay[cell.key] ?? []"
                :key="event.id"
                class="program-month-event"
              >
                <button
                  class="program-month-event-button"
                  :class="{ active: selectedMonthEventId === event.id }"
                  type="button"
                  @click="selectMonthEvent(event.id)"
                >
                  <strong>{{ formatMonthEventTime(event.starts_at) }}</strong>
                  <span>{{ event.title }}</span>
                </button>
              </div>
            </div>
          </article>
        </div>
      </div>
    </template>

    <div v-if="selectedEvent" class="program-modal-overlay" role="presentation" @click="closeEventModal">
      <section class="program-modal" role="dialog" aria-modal="true" @click.stop>
        <header class="program-modal-head">
          <h3>{{ selectedEvent.title }}</h3>
          <button class="program-modal-close" type="button" aria-label="Chiudi" @click="closeEventModal">
            ×
          </button>
        </header>
        <span class="program-month-status">{{ statusLabelMap[selectedEvent.status] ?? selectedEvent.status }}</span>
        <p>
          {{ formatMonthEventDate(selectedEvent.starts_at) }}
          · {{ formatMonthEventTime(selectedEvent.starts_at) }} - {{ formatMonthEventTime(selectedEvent.ends_at) }}
        </p>
        <p>{{ selectedEvent.location }}</p>
        <button class="primary-button" type="button" @click="void openSelectedEventDetails()">
          Maggiori dettagli
        </button>
      </section>
    </div>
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
  flex-wrap: wrap;
  gap: 0.6rem;
  align-items: center;
  justify-content: flex-end;
  margin-bottom: 0.75rem;
}

.program-month-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem;
  margin-bottom: 0.75rem;
}

.program-nav {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.2rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface);
}

.program-nav strong {
  min-width: 180px;
  text-align: center;
  font-size: 0.84rem;
}

.program-month-label {
  text-transform: capitalize;
}

.program-month-picker-label {
  font-size: 0.78rem;
  color: var(--muted);
}

.program-month-picker {
  min-width: 190px;
  height: 2.15rem;
  padding: 0 0.65rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--line);
  background: var(--paper);
  color: var(--ink);
  font-size: 0.84rem;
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

.program-event-button {
  width: 100%;
  text-align: left;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--paper);
  padding: 0.45rem;
  cursor: pointer;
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

.program-month-calendar {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--container);
  overflow: auto;
}

.program-month-head {
  display: grid;
  grid-template-columns: repeat(7, minmax(130px, 1fr));
  border-bottom: 1px solid var(--line);
  background: var(--surface-strong);
}

.program-month-head span {
  padding: 0.65rem;
  border-right: 1px solid var(--line);
  text-align: center;
  font-size: 0.76rem;
  font-weight: 650;
  text-transform: uppercase;
}

.program-month-head span:last-child {
  border-right: 0;
}

.program-month-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(130px, 1fr));
}

.program-month-cell {
  min-height: 122px;
  border-right: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
  padding: 0.48rem;
  display: flex;
  flex-direction: column;
  gap: 0.38rem;
}

.program-month-cell:nth-child(7n) {
  border-right: 0;
}

.program-month-cell.is-outside {
  background: var(--surface);
}

.program-month-cell.is-today .program-month-cell-head span {
  background: var(--accent-soft);
  color: var(--ink);
}

.program-month-cell-head {
  display: flex;
  justify-content: flex-end;
}

.program-month-cell-head span {
  min-width: 1.75rem;
  height: 1.75rem;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.78rem;
  color: var(--muted);
}

.program-month-events {
  display: grid;
  gap: 0.25rem;
}

.program-month-event {
  border-radius: var(--radius-sm);
}

.program-month-event strong,
.program-month-event span {
  display: block;
}

.program-month-event strong {
  font-size: 0.73rem;
}

.program-month-event span {
  font-size: 0.75rem;
  color: var(--ink-soft);
}

.program-month-event-button {
  width: 100%;
  text-align: left;
  padding: 0.24rem 0.34rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--paper);
  cursor: pointer;
}

.program-month-event-button.active {
  border-color: var(--accent);
  background: color-mix(in srgb, var(--accent-soft) 50%, var(--paper));
}

.program-modal-overlay {
  position: fixed;
  inset: 0;
  background: color-mix(in srgb, var(--ink) 35%, transparent);
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 1rem;
  z-index: 1200;
}

.program-modal {
  width: min(520px, 100%);
  border-radius: var(--radius);
  border: 1px solid var(--line);
  background: var(--paper);
  padding: 1rem;
}

.program-modal-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.6rem;
  margin-bottom: 0.45rem;
}

.program-modal h3 {
  margin: 0;
  font-size: 0.96rem;
}

.program-modal p {
  margin: 0 0 0.4rem;
  color: var(--ink-soft);
  font-size: 0.84rem;
}

.program-modal p:last-of-type {
  margin-bottom: 0.8rem;
}

.program-modal-close {
  border: 0;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  font-size: 1.2rem;
  line-height: 1;
}

.program-month-status {
  border-radius: 999px;
  border: 1px solid var(--line);
  padding: 0.15rem 0.5rem;
  font-size: 0.74rem;
  color: var(--muted);
}

@media (max-width: 960px) {
  .program-week-toolbar {
    justify-content: flex-start;
  }

  .program-nav {
    width: 100%;
    justify-content: space-between;
  }

  .program-nav strong {
    min-width: auto;
    flex: 1;
  }
}
</style>