<script setup lang="ts">
import StaffShell from '../components/StaffShell.vue'

const stats = [
  { label: 'Ore totali', value: '24' },
  { label: 'Eventi completati', value: '1' },
  { label: 'Volontari attivi', value: '2' },
]
</script>

<template>
  <StaffShell title="Report ore" subtitle="Blocco iniziale per metriche aggregate e futura esportazione CSV.">
    <div class="stats-grid">
      <article v-for="stat in stats" :key="stat.label" class="stat-card">
        <div class="muted">{{ stat.label }}</div>
        <div class="metric">{{ stat.value }}</div>
      </article>
    </div>
  </StaffShell>
</template>
