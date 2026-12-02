import { useEffect, useState } from 'react'
import './App.css'

type ApiStatus = 'checking' | 'available' | 'unavailable'

type Health = {
  service: 'inventory-api'
  status: 'ok'
  database: 'not_checked'
}

function isHealth(value: unknown): value is Health {
  if (typeof value !== 'object' || value === null) return false
  const result = value as Record<string, unknown>
  return result.service === 'inventory-api' &&
    result.status === 'ok' &&
    result.database === 'not_checked'
}

function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking')

  useEffect(() => {
    const controller = new AbortController()

    async function checkApi() {
      try {
        const response = await fetch('/api/v1/health', {
          signal: controller.signal,
          headers: { Accept: 'application/json' },
        })
        if (!response.ok || !isHealth(await response.json())) {
          setApiStatus('unavailable')
          return
        }
        setApiStatus('available')
      } catch {
        if (!controller.signal.aborted) setApiStatus('unavailable')
      }
    }

    void checkApi()
    return () => controller.abort()
  }, [])

  return (
    <main className="workspace">
      <header className="workspace-header">
        <span className="mark" aria-hidden="true">I</span>
        <div>
          <p className="eyebrow">InventoryMS</p>
          <h1>Engineering foundation</h1>
        </div>
      </header>
      <section className="status-panel" aria-labelledby="status-heading">
        <h2 id="status-heading">Service status</h2>
        <p role="status" aria-live="polite">
          {apiStatus === 'checking' && 'Checking API availability…'}
          {apiStatus === 'available' && 'API available. Database connection has not been checked.'}
          {apiStatus === 'unavailable' && 'API unavailable. Start the backend service to connect this workspace.'}
        </p>
      </section>
      <p className="footnote">Operational screens will follow after the data and API migration.</p>
    </main>
  )
}

export default App
