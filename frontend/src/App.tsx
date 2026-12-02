import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, SignIn } from './auth'
import { useAuth } from './auth-context'
import { Shell } from './Shell'
import { Dashboard } from './pages/Dashboard'
import { ResourcePage } from './pages/ResourcePage'
import './App.css'

const queryClient = new QueryClient({ defaultOptions: {
  queries: { retry: 1, staleTime: 30_000, refetchOnWindowFocus: false },
} })

function Workspace() {
  const { token } = useAuth()
  if (!token) return <SignIn />
  return <Shell><Routes>
    <Route path="/dashboard" element={<Dashboard />} />
    <Route path="/products" element={<ResourcePage resource="products" />} />
    <Route path="/warehouses" element={<ResourcePage resource="warehouses" />} />
    <Route path="/vendors" element={<ResourcePage resource="vendors" />} />
    <Route path="/orders" element={<ResourcePage resource="orders" />} />
    <Route path="/shipments" element={<ResourcePage resource="shipments" />} />
    <Route path="*" element={<Navigate to="/dashboard" replace />} />
  </Routes></Shell>
}

function App() {
  return <QueryClientProvider client={queryClient}>
    <AuthProvider><BrowserRouter><Workspace /></BrowserRouter></AuthProvider>
  </QueryClientProvider>
}

export default App
