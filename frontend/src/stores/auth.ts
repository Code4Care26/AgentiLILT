import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import client from '../api/client'

type LoginPayload = {
    email: string
    password: string
}

type LoginResponse = {
    access_token: string
    user: StaffUser
}

export type StaffUser = {
    id: string
    email: string
}

export type StaffProfile = StaffUser & {
    is_active: boolean
    created_at: string
    updated_at: string
}

type AccountUpdatePayload = {
    email?: string
    current_password: string
    new_password?: string
}

const TOKEN_KEY = 'lilt_token'
const USER_KEY = 'lilt_user_email'
const USER_ID_KEY = 'lilt_user_id'

export const useAuthStore = defineStore('auth', () => {
    const token = ref('')
    const email = ref('')
    const userId = ref('')

    const isAuthenticated = computed(() => token.value.length > 0)

    const hydrate = () => {
        token.value = localStorage.getItem(TOKEN_KEY) ?? ''
        email.value = localStorage.getItem(USER_KEY) ?? ''
        userId.value = localStorage.getItem(USER_ID_KEY) ?? ''
    }

    const login = async (payload: LoginPayload) => {
        const response = await client.post<LoginResponse>('/auth/login', payload)

        token.value = response.data.access_token
        email.value = response.data.user.email
        userId.value = response.data.user.id

        localStorage.setItem(TOKEN_KEY, token.value)
        localStorage.setItem(USER_KEY, email.value)
        localStorage.setItem(USER_ID_KEY, userId.value)
    }

    const fetchProfile = async () => {
        const response = await client.get<StaffProfile>('/auth/me/profile')
        email.value = response.data.email
        userId.value = response.data.id
        localStorage.setItem(USER_KEY, email.value)
        localStorage.setItem(USER_ID_KEY, userId.value)
        return response.data
    }

    const updateAccount = async (payload: AccountUpdatePayload) => {
        const response = await client.patch<StaffProfile>('/auth/me', payload)
        email.value = response.data.email
        userId.value = response.data.id
        localStorage.setItem(USER_KEY, email.value)
        localStorage.setItem(USER_ID_KEY, userId.value)
        return response.data
    }

    const logout = () => {
        token.value = ''
        email.value = ''
        userId.value = ''
        localStorage.removeItem(TOKEN_KEY)
        localStorage.removeItem(USER_KEY)
        localStorage.removeItem(USER_ID_KEY)
    }

    return {
        email,
        fetchProfile,
        isAuthenticated,
        hydrate,
        login,
        logout,
        token,
        updateAccount,
        userId,
    }
})
