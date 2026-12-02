import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { apiGet, apiHealth } from './api/client'
import { AuthContext, useAuth } from './auth-context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(null)
  const [session, setSession] = useState(0)
  const queryClient = useQueryClient()

  async function signIn(value: string) {
    const candidate = value.trim()
    if (!candidate) throw new Error('Enter an access token.')
    await apiGet('/api/v1/products', candidate)
    queryClient.clear()
    setSession(previous => previous + 1)
    setToken(candidate)
  }

  function signOut() {
    setToken(null)
    setSession(previous => previous + 1)
    queryClient.clear()
  }

  return <AuthContext.Provider value={{ token, session, signIn, signOut }}>{children}</AuthContext.Provider>
}

export function SignIn() {
  const { signIn } = useAuth()
  const [value, setValue] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [online, setOnline] = useState<boolean | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    void apiHealth(controller.signal).then(result => {
      if (!controller.signal.aborted) setOnline(result)
    })
    return () => controller.abort()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await signIn(value)
      setValue('')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Sign in failed.')
    } finally {
      setSubmitting(false)
    }
  }

  return <><a className="skip-link" href="#main-content">Skip to content</a>
    <main className="signin-page" id="main-content" tabIndex={-1}>
    <div className="signin-brand" aria-label="InventoryMS">
      <span className="brand-mark" aria-hidden="true">I</span>
      <span>InventoryMS</span>
    </div>
    <section className="signin-card" aria-labelledby="signin-heading">
      <p className="eyebrow">Operations workspace</p>
      <h1 id="signin-heading">Inventory, in view.</h1>
      <p className="muted">Enter your assigned access token to connect to inventory data.</p>
      <form onSubmit={event => { void submit(event) }}>
        <label htmlFor="access-token">Access token</label>
        <input id="access-token" name="access-token" type="password" autoComplete="off"
          value={value} onChange={event => setValue(event.target.value)} required />
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="button button-primary" type="submit" disabled={submitting}>
          {submitting ? 'Connecting…' : 'Connect workspace'}
        </button>
      </form>
      <p className="signin-note">Your token stays in this tab and clears when you sign out or reload.</p>
    </section>
    <p className="service-state" role="status">
      <span className={`service-dot ${online === true ? 'online' : ''}`} aria-hidden="true" />
      {online === null ? 'Checking API' : online ? 'API online' : 'API unavailable'}
    </p>
  </main></>
}
