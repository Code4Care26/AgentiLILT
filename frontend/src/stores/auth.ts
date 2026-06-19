import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import client from '../api/client'

type LoginPayload = {
    email: string
    password: string
}

type LoginResponse = {
    access_token: string
    user: {
        email: string
        name: string
    }
}

const TOKEN_KEY = 'lilt_token'
const USER_KEY = 'lilt_user_email'

export const useAuthStore = defineStore('auth', () => {
    const token = ref('')
    const email = ref('')

    const isAuthenticated = computed(() => token.value.length > 0)

    const hydrate = () => {
        token.value = localStorage.getItem(TOKEN_KEY) ?? ''
        email.value = localStorage.getItem(USER_KEY) ?? ''
    }

    const login = async (payload: LoginPayload) => {
        const response = await client.post<LoginResponse>('/auth/login', payload)

        token.value = response.data.access_token
        email.value = response.data.user.email

        localStorage.setItem(TOKEN_KEY, token.value)
        localStorage.setItem(USER_KEY, email.value)
    }

    const logout = () => {
        token.value = ''
        email.value = ''
        localStorage.removeItem(TOKEN_KEY)
        localStorage.removeItem(USER_KEY)
    }

    return {
        email,
        isAuthenticated,
        hydrate,
        login,
        logout,
        token,
    }
})
