import { createContext, useContext } from 'react'

export type AuthState = {
  checkingSession: boolean
  role: 'reader' | 'writer' | null
  subject: string | null
  expiresAt: string | null
  session: number
  signIn: (userId: string, password: string) => Promise<void>
  signOut: () => Promise<void>
}

export const AuthContext = createContext<AuthState | null>(null)

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('AuthProvider is missing')
  return context
}
