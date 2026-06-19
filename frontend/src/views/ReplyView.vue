<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const note = ref('')
const response = ref('pending')

const token = computed(() => String(route.params.token ?? 'demo-accept'))

const choose = (value: 'accepted' | 'declined') => {
  response.value = value
}
</script>

<template>
  <div class="reply-page">
    <section class="reply-card">
      <span class="pill">Token {{ token }}</span>
      <h1>Risposta volontario</h1>
      <p class="muted">Pagina pubblica mobile-first per confermare o rifiutare la partecipazione.</p>

      <div class="reply-form">
        <button class="primary-button" type="button" @click="choose('accepted')">Accetto</button>
        <button class="secondary-button" type="button" @click="choose('declined')">Non posso</button>

        <label class="field">
          <span>Nota facoltativa</span>
          <textarea v-model="note" placeholder="Aggiungi un messaggio per lo staff"></textarea>
        </label>

        <div>
          <strong>Stato corrente:</strong>
          <span> {{ response }}</span>
        </div>
      </div>
    </section>
  </div>
</template>
