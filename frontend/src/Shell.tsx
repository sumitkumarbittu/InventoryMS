import { Fragment, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { useAuth } from './auth-context'
import { useTheme } from './theme-context'
import { Icon } from './icons'

const links = [
  ['/dashboard', 'Overview', 'overview'], ['/products', 'Products', 'products'],
  ['/warehouses', 'Warehouses', 'warehouses'], ['/vendors', 'Suppliers', 'vendors'],
  ['/orders', 'Orders', 'orders'], ['/shipments', 'Shipments', 'shipments'],
  ['/predictive', 'Demand Forecasts', 'predictive'],
  ['/stockouts', 'Stockout Alerts', 'datasets'],
  ['/replenishment', 'Reorder Recommendations', 'research'],
  ['/insights', 'Supplier & ABC Insights', 'insights'],
] as const

export function Shell({ children }: { children: ReactNode }) {
  const { signOut, role, subject } = useAuth()
  const { dark, toggle } = useTheme()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const [logoutError, setLogoutError] = useState<string | null>(null)
  const menuButton = useRef<HTMLButtonElement>(null)
  const sidebar = useRef<HTMLElement>(null)
  const main = useRef<HTMLElement>(null)
  const returnFocus = useRef<'menu' | 'main' | null>(null)

  useEffect(() => {
    if (!menuOpen && returnFocus.current) {
      (returnFocus.current === 'main' ? main.current : menuButton.current)?.focus()
      returnFocus.current = null
    }
  }, [menuOpen])

  useEffect(() => {
    if (!menuOpen) return
    sidebar.current?.querySelector<HTMLElement>('a')?.focus()
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        returnFocus.current = 'menu'
        setMenuOpen(false)
      }
      if (event.key !== 'Tab' || !sidebar.current) return
      const items = [...sidebar.current.querySelectorAll<HTMLElement>('a, button:not([disabled])')]
      if (!items.length) return
      const first = items[0], last = items[items.length - 1]
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [menuOpen])

  function closeMenu(focusMain = false) {
    returnFocus.current = focusMain ? 'main' : 'menu'
    setMenuOpen(false)
  }
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside ref={sidebar} className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`} aria-label="Primary">
      <div className="sidebar-brand"><span className="brand-mark" aria-hidden="true">AI</span>
        <div><strong>AI IMS</strong></div></div>
      <nav aria-label="Main navigation"><p className="nav-label">Workspace</p>
        {links.map(([to, label, mark]) => <Fragment key={to}>
          {to === '/predictive' && <p className="nav-label decision-nav-label">Decision support</p>}
          <NavLink to={to}
          className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
          onClick={() => { if (menuOpen) closeMenu(true) }}>
          <span className="nav-mark"><Icon name={mark} /></span>{label}
        </NavLink></Fragment>)}</nav>
      <div className="sidebar-bottom"><div className="session-card">
        <span className="session-indicator" aria-hidden="true" />
        <div><strong>{subject}</strong><small>{role === 'writer' ? 'Edit access' : 'Read-only access'}</small></div></div>
        <button className="text-button" type="button" onClick={() => {
          setLogoutError(null)
          void signOut().catch(() => setLogoutError('Could not revoke this session. Retry sign out.'))
        }}>Sign out</button>
        {logoutError && <p className="form-error" role="alert">{logoutError}</p>}</div>
    </aside>
    {menuOpen && <button className="menu-scrim" aria-label="Close navigation"
      type="button" onClick={() => closeMenu()} />}
    <div className="main-column" inert={menuOpen}>
      <header className="topbar"><button ref={menuButton} className="menu-button" type="button"
        aria-label="Open navigation" aria-expanded={menuOpen}
        onClick={() => setMenuOpen(value => !value)}><Icon name="menu" /></button>
        <div className="topbar-breadcrumb">Dexter Manufacturing <span aria-hidden="true">/</span>
          <strong>{location.pathname.startsWith('/training') ? 'Training data' : links.find(([to]) => to === location.pathname)?.[1] ?? 'Workspace'}</strong></div>
        <div className="topbar-actions"><NavLink to="/training" className="button button-outline">Training data</NavLink>
          <button className="theme-button" type="button"
            aria-label={`Switch to ${dark ? 'light' : 'dark'} theme`}
            onClick={toggle}><Icon name={dark ? 'sun' : 'moon'} /></button></div>
      </header>
      {import.meta.env.VITE_IMS_DEMO_MODE === '1' && <div className="demo-banner" role="note">
        Dexter Manufacturing · Illustrative presentation records
      </div>}
      <main ref={main} id="main-content" tabIndex={-1} className="page-content">{children}</main>
    </div>
  </div>
}
