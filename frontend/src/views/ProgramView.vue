<script setup lang="ts">
import { ref } from 'vue'

import StaffShell from '../components/StaffShell.vue'

type ProgramTab = 'week' | 'month'

const activeTab = ref<ProgramTab>('week')

const programTabs: Array<{ id: ProgramTab; label: string }> = [
  { id: 'week', label: 'Settimana' },
  { id: 'month', label: 'Mese' },
]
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

    <template v-if="activeTab === 'week'"></template>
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
</style>