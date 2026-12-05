import React, { createContext, useContext, useEffect, useState } from 'react'
import api from '@/services/api/client'
import type { User } from '@/types'

interface AuthContextValue {
  user: User | null
  token: string | null
  loading: boolean
  loginWithToken: (token: string, user?: User) => Promise<void>
  logout: () => void
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('goat_crm_token'))
  const [user, setUser] = useState<User | null>(() => {
    const raw = localStorage.getItem('goat_crm_user')
    try {
      return raw ? JSON.parse(raw) : null
    } catch {
      return null
    }
  })
  const [loading, setLoading] = useState<boolean>(Boolean(token && !user))

  const refreshUser = async () => {
    if (!localStorage.getItem('goat_crm_token')) {
      setUser(null)
      setLoading(false)
      return
    }
    try {
      const res = await api.get<User>('/auth/me')
      setUser(res.data)
      localStorage.setItem('goat_crm_user', JSON.stringify(res.data))
    } catch {
      localStorage.removeItem('goat_crm_token')
      localStorage.removeItem('goat_crm_user')
      setToken(null)
      setUser(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (token) {
      refreshUser()
    } else {
      setLoading(false)
    }
  }, [token])

  const loginWithToken = async (newToken: string, initialUser?: User) => {
    localStorage.setItem('goat_crm_token', newToken)
    setToken(newToken)
    if (initialUser) {
      localStorage.setItem('goat_crm_user', JSON.stringify(initialUser))
      setUser(initialUser)
      setLoading(false)
    } else {
      await refreshUser()
    }
  }

  const logout = () => {
    localStorage.removeItem('goat_crm_token')
    localStorage.removeItem('goat_crm_user')
    setToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, token, loading, loginWithToken, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
