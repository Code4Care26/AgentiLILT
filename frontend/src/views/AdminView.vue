<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, reactive, ref } from 'vue'

import client from '../api/client'
import StaffShell from '../components/StaffShell.vue'
import { type StaffProfile, useAuthStore } from '../stores/auth'

type AdminTab = 'profile' | 'admins' | 'account'

const authStore = useAuthStore()
const activeTab = ref<AdminTab>('profile')
const profile = ref<StaffProfile | null>(null)
const admins = ref<StaffProfile[]>([])
const isProfileLoading = ref(false)
const isAdminsLoading = ref(false)
const isAccountLoading = ref(false)
const isAccountSubmitting = ref(false)
const profileErrorMessage = ref('')
const adminsErrorMessage = ref('')
const accountErrorMessage = ref('')
const accountSuccessMessage = ref('')

const accountForm = reactive({
  email: '',
  currentPassword: '',
  newPassword: '',
  confirmPassword: '',
})

const tabs: Array<{ id: AdminTab; label: string }> = [
  { id: 'profile', label: 'Profilo' },
  { id: 'admins', label: 'Altri admin' },
  { id: 'account', label: 'Account' },
]

const adminsCountLabel = computed(() => `${admins.value.length} account oltre al tuo`)

const formatDate = (value: string): string => {
  const date = new Date(value)
  return new Intl.DateTimeFormat('it-IT', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(date)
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

const readErrorMessage = (error: unknown, fallback: string): string => {
  if (axios.isAxiosError(error)) {
    return error.response?.data?.detail ?? fallback
  }
  return fallback
}

const loadProfile = async () => {
  isProfileLoading.value = true
  profileErrorMessage.value = ''

  try {
    profile.value = await authStore.fetchProfile()
  } catch (error) {
    profileErrorMessage.value = readErrorMessage(error, 'Impossibile caricare il profilo')
  } finally {
    isProfileLoading.value = false
  }
}

const loadAccount = async () => {
  isAccountLoading.value = true
  accountErrorMessage.value = ''

  try {
    const loadedProfile = await authStore.fetchProfile()
    profile.value = loadedProfile
    accountForm.email = loadedProfile.email
  } catch (error) {
    accountErrorMessage.value = readErrorMessage(error, 'Impossibile caricare il tuo account')
  } finally {
    isAccountLoading.value = false
  }
}

const loadAdmins = async () => {
  isAdminsLoading.value = true
  adminsErrorMessage.value = ''

  try {
    const response = await client.get<StaffProfile[]>('/auth/staff')
    admins.value = response.data
  } catch (error) {
    adminsErrorMessage.value = readErrorMessage(error, 'Impossibile caricare gli admin')
  } finally {
    isAdminsLoading.value = false
  }
}

const selectTab = (tab: AdminTab) => {
  activeTab.value = tab

  if (tab === 'admins' && admins.value.length === 0) {
    void loadAdmins()
  }

  if (tab === 'account' && !accountForm.email) {
    void loadAccount()
  }
}

const submitAccount = async () => {
  accountErrorMessage.value = ''
  accountSuccessMessage.value = ''

  if (accountForm.newPassword && accountForm.newPassword !== accountForm.confirmPassword) {
    accountErrorMessage.value = 'Le nuove password non coincidono'
    return
  }

  isAccountSubmitting.value = true

  try {
    const updatedProfile = await authStore.updateAccount({
      email: accountForm.email,
      current_password: accountForm.currentPassword,
      new_password: accountForm.newPassword || undefined,
    })
    profile.value = updatedProfile
    accountForm.email = updatedProfile.email
    accountForm.currentPassword = ''
    accountForm.newPassword = ''
    accountForm.confirmPassword = ''
    accountSuccessMessage.value = 'Account aggiornato correttamente'
  } catch (error) {
    accountErrorMessage.value = readErrorMessage(error, 'Impossibile aggiornare account')
  } finally {
    isAccountSubmitting.value = false
  }
}

onMounted(() => {
  void loadProfile()
  void loadAccount()
})
</script>

<template>
  <StaffShell title="Admin" subtitle="Gestisci profilo, altri admin e informazioni del tuo account.">
    <div class="admin-page">
      <div class="admin-tabs" role="tablist" aria-label="Sezioni admin">
        <button
          v-for="tab in tabs"
          :key="tab.id"
          class="admin-tab"
          :class="{ active: activeTab === tab.id }"
          type="button"
          role="tab"
          :aria-selected="activeTab === tab.id"
          @click="selectTab(tab.id)"
        >
          {{ tab.label }}
        </button>
      </div>

      <section v-if="activeTab === 'profile'" class="page-card admin-profile-card" role="tabpanel">
        <p v-if="profileErrorMessage" class="alert alert--error">
          <span class="alert-icon">!</span>
          <span>{{ profileErrorMessage }}</span>
        </p>

        <div v-if="isProfileLoading" class="empty-state">
          <p class="muted">Caricamento profilo...</p>
        </div>

        <template v-else-if="profile">
          <div class="admin-profile-head">
            <div class="admin-avatar" aria-hidden="true">{{ profile.email.slice(0, 1).toUpperCase() }}</div>
            <div class="admin-profile-title">
              <h2>{{ profile.email }}</h2>
              <span class="pill" :class="profile.is_active ? 'pill--success' : 'pill--danger'">
                {{ profile.is_active ? 'Attivo' : 'Disattivato' }}
              </span>
            </div>
          </div>

          <dl class="admin-detail-list">
            <div class="detail-row">
              <dt>ID account</dt>
              <dd>{{ profile.id }}</dd>
            </div>
            <div class="detail-row">
              <dt>Username o email</dt>
              <dd>{{ profile.email }}</dd>
            </div>
            <div class="detail-row">
              <dt>Creato il</dt>
              <dd>{{ formatDateTime(profile.created_at) }}</dd>
            </div>
            <div class="detail-row">
              <dt>Ultimo aggiornamento</dt>
              <dd>{{ formatDateTime(profile.updated_at) }}</dd>
            </div>
          </dl>
        </template>
      </section>

      <section v-else-if="activeTab === 'admins'" class="surface-panel admin-list-panel" role="tabpanel">
        <header class="panel-header">
          <div>
            <h2>Admin registrati</h2>
            <p class="muted text-xs">{{ adminsCountLabel }}</p>
          </div>
          <button class="secondary-button" type="button" :disabled="isAdminsLoading" @click="loadAdmins">
            Aggiorna
          </button>
        </header>

        <p v-if="adminsErrorMessage" class="alert alert--error panel-feedback">
          <span class="alert-icon">!</span>
          <span>{{ adminsErrorMessage }}</span>
        </p>

        <div v-if="isAdminsLoading" class="empty-state">
          <p class="muted">Caricamento admin...</p>
        </div>

        <div v-else-if="admins.length" class="admin-table">
          <div class="admin-thead">
            <span>Username o email</span>
            <span>Stato</span>
            <span>Creato</span>
          </div>
          <div v-for="admin in admins" :key="admin.id" class="admin-trow">
            <div class="admin-identity">
              <strong>{{ admin.email }}</strong>
              <span class="muted">{{ admin.id }}</span>
            </div>
            <span class="pill" :class="admin.is_active ? 'pill--success' : 'pill--danger'">
              {{ admin.is_active ? 'Attivo' : 'Disattivato' }}
            </span>
            <span class="muted">{{ formatDate(admin.created_at) }}</span>
          </div>
        </div>

        <div v-else class="empty-state">
          <p class="muted">Non ci sono altri admin registrati.</p>
        </div>
      </section>

      <section v-else class="page-card account-settings-card" role="tabpanel">
        <form class="account-form" @submit.prevent="submitAccount">
          <label class="field">
            <span>Username o email</span>
            <input v-model="accountForm.email" type="text" autocomplete="username" :disabled="isAccountLoading" required />
          </label>

          <div class="form-grid-two">
            <label class="field">
              <span>Nuova password</span>
              <input v-model="accountForm.newPassword" type="password" autocomplete="new-password" minlength="8" />
            </label>

            <label class="field">
              <span>Conferma nuova password</span>
              <input v-model="accountForm.confirmPassword" type="password" autocomplete="new-password" minlength="8" />
            </label>
          </div>

          <div class="modal-divider" />

          <label class="field">
            <span>Password attuale</span>
            <input v-model="accountForm.currentPassword" type="password" autocomplete="current-password" required />
          </label>

          <p v-if="accountErrorMessage" class="alert alert--error">
            <span class="alert-icon">!</span>
            <span>{{ accountErrorMessage }}</span>
          </p>

          <p v-if="accountSuccessMessage" class="alert alert--success">
            <span class="alert-icon">i</span>
            <span>{{ accountSuccessMessage }}</span>
          </p>

          <div class="account-actions">
            <button class="primary-button" type="submit" :disabled="isAccountSubmitting || isAccountLoading">
              {{ isAccountSubmitting ? 'Salvataggio...' : 'Salva modifiche' }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </StaffShell>
</template>
