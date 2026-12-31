import { createContext, useContext, useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api, getToken, setToken, setUnauthorizedHandler, type User } from '../api/client'

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (data: { email: string; username: string; name: string; password: string }) => Promise<void>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(() => Boolean(getToken()))

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null)
      queryClient.clear()
    })
    return () => {
      setUnauthorizedHandler(null)
    }
  }, [queryClient])

  useEffect(() => {
    if (!getToken()) {
      return
    }
    let cancelled = false
    api
      .me()
      .then((me) => {
        if (!cancelled) {
          setUser(me)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setToken(null)
          setUser(null)
          queryClient.clear()
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [queryClient])

  const login = async (email: string, password: string) => {
    queryClient.clear()
    const { access_token } = await api.login({ email, password })
    setToken(access_token)
    try {
      const me = await api.me()
      setUser(me)
    } catch (err) {
      setToken(null)
      setUser(null)
      queryClient.clear()
      throw err
    }
  }

  const register = async (data: { email: string; username: string; name: string; password: string }) => {
    queryClient.clear()
    const { access_token } = await api.register(data)
    setToken(access_token)
    try {
      const me = await api.me()
      setUser(me)
    } catch (err) {
      setToken(null)
      setUser(null)
      queryClient.clear()
      throw err
    }
  }

  const logout = async () => {
    try {
      await api.logout()
    } finally {
      setToken(null)
      setUser(null)
      queryClient.clear()
    }
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider')
  }
  return ctx
}
