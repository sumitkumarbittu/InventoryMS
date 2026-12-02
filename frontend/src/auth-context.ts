import { createContext, useContext } from 'react'

export type AuthState = {
  token: string | null
  session: number
  signIn: (value: string) => Promise<void>
  signOut: () => void
}

export const AuthContext = createContext<AuthState | null>(null)

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('AuthProvider is missing')
  return context
}
