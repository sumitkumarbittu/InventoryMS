import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { useAuth } from './auth-context'

const links = [
  ['/dashboard', 'Overview', '◫'], ['/products', 'Products', '▦'],
  ['/warehouses', 'Warehouses', '▣'], ['/vendors', 'Suppliers', '◇'],
  ['/orders', 'Orders', '≡'], ['/shipments', 'Shipments', '⇄'],
] as const

export function Shell({ children }: { children: ReactNode }) {
  const { signOut } = useAuth()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const [dark, setDark] = useState(() => localStorage.getItem('ims-theme') === 'dark')

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    localStorage.setItem('ims-theme', dark ? 'dark' : 'light')
  }, [dark])
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`} aria-label="Primary">
      <div className="sidebar-brand"><span className="brand-mark" aria-hidden="true">I</span>
        <div><strong>InventoryMS</strong><small>Operations</small></div></div>
      <nav aria-label="Main navigation"><p className="nav-label">Workspace</p>
        {links.map(([to, label, mark]) => <NavLink key={to} to={to}
          className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
          onClick={() => setMenuOpen(false)}>
          <span className="nav-mark" aria-hidden="true">{mark}</span>{label}
        </NavLink>)}</nav>
      <div className="sidebar-bottom"><div className="session-card">
        <span className="session-indicator" aria-hidden="true" />
        <div><strong>Connected</strong><small>Session active in this tab</small></div></div>
        <button className="text-button" type="button" onClick={signOut}>Sign out</button></div>
    </aside>
    {menuOpen && <button className="menu-scrim" aria-label="Close navigation"
      type="button" onClick={() => setMenuOpen(false)} />}
    <div className="main-column">
      <header className="topbar"><button className="menu-button" type="button"
        aria-label="Open navigation" aria-expanded={menuOpen}
        onClick={() => setMenuOpen(value => !value)}>☰</button>
        <div className="topbar-breadcrumb">InventoryMS <span aria-hidden="true">/</span>
          <strong>{links.find(([to]) => to === location.pathname)?.[1] ?? 'Workspace'}</strong></div>
        <button className="theme-button" type="button"
          aria-label={`Switch to ${dark ? 'light' : 'dark'} theme`}
          onClick={() => setDark(value => !value)}>{dark ? '☀' : '☾'}</button>
      </header>
      <main id="main-content" tabIndex={-1} className="page-content">{children}</main>
    </div>
  </div>
}
