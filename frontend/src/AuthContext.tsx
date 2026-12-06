import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { apiRequest, cancelRequests } from './api'

export type User = { id: number, username: string, role: 'admin' | 'viewer', is_active: boolean, created_at: string }
type Session = { token: string, user: User }
type AuthContextValue = { session: Session | null, login: (username: string, password: string) => Promise<void>, logout: () => void }

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const sessionRef = useRef<Session | null>(null)
  const generation = useRef(0)

  useEffect(() => {
    const unauthorized = (event: Event) => {
      const expiredToken = (event as CustomEvent<string>).detail
      if (sessionRef.current?.token === expiredToken) {
        generation.current += 1
        cancelRequests()
        sessionRef.current = null
        setSession(null)
      }
    }
    window.addEventListener('netpulse:unauthorized', unauthorized)
    return () => { window.removeEventListener('netpulse:unauthorized', unauthorized); cancelRequests() }
  }, [])

  async function login(username: string, password: string) {
    const attempt = ++generation.current
    const result = await apiRequest<{ access_token: string }>('/auth/login', { method: 'POST', body: { username, password } })
    const user = await apiRequest<User>('/auth/me', { token: result.access_token })
    if (attempt === generation.current) {
      sessionRef.current = { token: result.access_token, user }
      setSession(sessionRef.current)
    }
  }

  function logout() {
    generation.current += 1
    cancelRequests()
    sessionRef.current = null
    setSession(null)
  }

  return <AuthContext.Provider value={{ session, login, logout }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('Authentication provider is missing')
  return value
}