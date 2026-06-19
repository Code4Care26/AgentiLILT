<script setup lang="ts">
import StaffShell from '../components/StaffShell.vue'

const events = [
  {
    id: 'evt-open',
    title: 'Tour della Prevenzione - Milano',
    status: 'Aperto',
    date: '15 luglio 2026',
    slots: '1 / 2 confermati',
  },
  {
    id: 'evt-draft',
    title: 'Raccolta fondi - Como',
    status: 'Bozza',
    date: '3 agosto 2026',
    slots: '0 / 4 confermati',
  },
]
</script>

<template>
  <StaffShell title="Eventi" subtitle="Prima base navigabile per elenco eventi e ingresso alla schermata di dettaglio.">
    <div class="hero-grid">
      <article v-for="event in events" :key="event.id" class="list-card">
        <div class="section-header">
          <strong>{{ event.title }}</strong>
          <span class="pill">{{ event.status }}</span>
        </div>
        <p class="muted">{{ event.date }}</p>
        <p>{{ event.slots }}</p>
      </article>
    </div>
  </StaffShell>
</template>
