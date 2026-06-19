<script setup lang="ts">
import StaffShell from '../components/StaffShell.vue'

const volunteers = [
  { name: 'Giulia Rinaldi', phone: '+39 333 1112233', tags: 'tour, milano' },
  { name: 'Marco Conti', phone: '+39 333 9998887', tags: 'fundraising' },
]
</script>

<template>
  <StaffShell title="Volontari" subtitle="Directory iniziale con spazio per import CSV, ricerca e gestione candidatura.">
    <div class="two-column">
      <section class="list-card">
        <div class="section-header">
          <strong>Elenco contatti</strong>
          <button class="secondary-button" type="button">Importa CSV</button>
        </div>

        <ul class="list">
          <li v-for="volunteer in volunteers" :key="volunteer.phone">
            <div>
              <strong>{{ volunteer.name }}</strong>
              <p class="muted">{{ volunteer.phone }}</p>
            </div>
            <span>{{ volunteer.tags }}</span>
          </li>
        </ul>
      </section>

      <section class="list-card">
        <strong>Prossimo step</strong>
        <p class="muted">Collegare questo elenco a GET /api/volunteers e aggiungere modal di creazione.</p>
      </section>
    </div>
  </StaffShell>
</template>
