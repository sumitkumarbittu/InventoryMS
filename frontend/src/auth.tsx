import { useCallback, useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { ApiError, apiGet, apiReadiness, apiRequest } from './api/client'
import type { ApiReadiness } from './api/client'
import { AuthContext, useAuth } from './auth-context'
import { useTheme } from './theme-context'
import { Icon } from './icons'

type Identity = { subject: string, role: 'reader' | 'writer', can_write: boolean,
  expires_at: string | null }

export function AuthProvider({ children }: { children: ReactNode }) {
  const [checkingSession, setCheckingSession] = useState(true)
  const [role, setRole] = useState<'reader' | 'writer' | null>(null)
  const [subject, setSubject] = useState<string | null>(null)
  const [expiresAt, setExpiresAt] = useState<string | null>(null)
  const [session, setSession] = useState(0)
  const queryClient = useQueryClient()

  const acceptIdentity = useCallback((identity: Identity) => {
    if (!identity.subject || !['reader', 'writer'].includes(identity.role) ||
      identity.can_write !== (identity.role === 'writer') ||
      (identity.expires_at !== null && (!Number.isFinite(Date.parse(identity.expires_at)) ||
        Date.parse(identity.expires_at) <= Date.now()))) {
      throw new Error('The API returned an invalid session capability.')
    }
    queryClient.clear()
    setSession(previous => previous + 1)
    setRole(identity.role)
    setSubject(identity.subject)
    setExpiresAt(identity.expires_at)
  }, [queryClient])

  useEffect(() => {
    const controller = new AbortController()
    void apiGet<Identity>('/api/v1/session', controller.signal)
      .then(identity => { if (!controller.signal.aborted) acceptIdentity(identity) })
      .catch(() => undefined)
      .finally(() => { if (!controller.signal.aborted) setCheckingSession(false) })
    return () => controller.abort()
  }, [acceptIdentity])

  async function signIn(userId: string, password: string) {
    const identity = await apiRequest<Identity>('/api/v1/login', 'POST', {
      user_id: userId.trim(), password,
    })
    acceptIdentity(identity)
  }

  async function signOut() {
    if (role) {
      try {
        await apiRequest('/api/v1/logout', 'POST')
      } catch (cause) {
        if (!(cause instanceof ApiError && cause.status === 401)) throw cause
      }
    }
    clearSession()
  }

  const clearSession = useCallback(() => {
    setRole(null)
    setSubject(null)
    setExpiresAt(null)
    setSession(previous => previous + 1)
    queryClient.clear()
  }, [queryClient])

  useEffect(() => {
    if (!role || !expiresAt) return
    const delay = Date.parse(expiresAt) - Date.now()
    if (delay <= 0) { clearSession(); return }
    const timer = window.setTimeout(clearSession, Math.min(delay, 2_147_483_647))
    return () => window.clearTimeout(timer)
  }, [role, expiresAt, clearSession])

  useEffect(() => {
    window.addEventListener('ims-session-invalid', clearSession)
    return () => window.removeEventListener('ims-session-invalid', clearSession)
  }, [clearSession])

  return <AuthContext.Provider value={{ checkingSession, role, subject, expiresAt, session, signIn, signOut }}>{children}</AuthContext.Provider>
}

export function SignIn() {
  const { signIn } = useAuth()
  const { dark, toggle } = useTheme()
  const [creating, setCreating] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [userId, setUserId] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [readiness, setReadiness] = useState<ApiReadiness | null>(null)
  const [check, setCheck] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    void apiReadiness(controller.signal).then(result => {
      if (!controller.signal.aborted) setReadiness(result)
    })
    return () => controller.abort()
  }, [check])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      if (creating) {
        await apiRequest('/api/v1/signup', 'POST', { user_id: userId.trim(), password })
        setCreating(false)
        setNotice('Viewer account created. Sign in with your new password.')
      } else {
        await signIn(userId, password)
      }
      setPassword('')
    } catch (cause) {
      if (cause instanceof ApiError && (cause.status === 503 || cause.status === 0)) {
        setCheck(previous => previous + 1)
      }
      setError(cause instanceof Error ? cause.message : 'Sign in failed.')
    } finally {
      setSubmitting(false)
    }
  }

  return <><a className="skip-link" href="#main-content">Skip to content</a>
    <main className="signin-page" id="main-content" tabIndex={-1}>
    <button className="theme-button signin-theme" type="button"
      aria-label={`Switch to ${dark ? 'light' : 'dark'} theme`} onClick={toggle}>
      <Icon name={dark ? 'sun' : 'moon'} />
    </button>
    <div className="signin-brand">
      <span className="brand-mark" aria-hidden="true">AI</span>
      <span>AI IMS</span>
    </div>
    <section className="signin-card" aria-labelledby="signin-heading">
      <p className="eyebrow">Operations workspace</p>
      <h1 id="signin-heading">{creating ? 'Create account' : 'Sign in'}</h1>
      <p className="muted">{creating ? 'New accounts have viewer access.' : 'Dexter Manufacturing workspace'}</p>
      {notice && <p role="status">{notice}</p>}
      <form onSubmit={event => { void submit(event) }}>
        <label htmlFor="user-id">User ID</label>
        <input id="user-id" name="username" autoComplete="username" maxLength={120}
          value={userId} onChange={event => setUserId(event.target.value)} required />
        <label htmlFor="password">Password</label>
        <input id="password" name="password" type="password" autoComplete={creating ? 'new-password' : 'current-password'} minLength={creating ? 12 : undefined}
          maxLength={256} value={password} onChange={event => setPassword(event.target.value)} required />
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="button button-primary" type="submit" disabled={submitting}>
          {submitting ? (creating ? 'Creating account…' : 'Signing in…') : (creating ? 'Create viewer account' : 'Sign in')}
        </button>
      </form>
      {import.meta.env.VITE_IMS_DEMO_MODE === '1' && <button className="button button-outline account-switch" type="button" disabled={submitting}
        onClick={() => { setCreating(!creating); setPassword(''); setNotice(null); setError(null) }}>
        {creating ? 'Back to sign in' : 'Create account'}
      </button>}
    </section>
    <div className="service-state">
      <span role="status"><span className={`service-dot ${readiness === 'ready' ? 'online' : ''}`} aria-hidden="true" />
        {readiness === null ? 'Checking database…' : readiness === 'ready' ? 'Database connected'
          : readiness === 'database-unavailable' ? 'Database unavailable' : 'API unavailable'}
      </span>
      {readiness && readiness !== 'ready' && <button className="button button-outline" type="button"
        onClick={() => { setReadiness(null); setCheck(previous => previous + 1) }}>Retry connection</button>}
    </div>
  </main></>
}
