import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ContextHelp } from './ContextHelp'
import { AuthProvider, SignIn } from './auth'
import { useAuth } from './auth-context'
import { Shell } from './Shell'
import { ThemeProvider } from './theme'
import { Dashboard } from './pages/Dashboard'
import { ResourcePage } from './pages/ResourcePage'
import { Datasets } from './pages/Datasets'
import { Predictive } from './pages/Predictive'
import { Research } from './pages/Research'
import { OperationalInsights } from './pages/OperationalInsights'
import { ManagerDecisions } from './pages/ManagerDecisions'
import { TrainingGuide } from './pages/TrainingGuide'
import './App.css'

const queryClient = new QueryClient({ defaultOptions: {
  queries: { retry: 1, staleTime: 30_000, refetchOnWindowFocus: false },
} })

function Workspace() {
  const { role, checkingSession } = useAuth()
  if (checkingSession) return <p role="status">Checking session…</p>
  if (!role) return <SignIn />
  return <Shell><Routes>
    <Route path="/dashboard" element={<Dashboard />} />
    <Route path="/products" element={<ResourcePage key="products" resource="products" />} />
    <Route path="/warehouses" element={<ResourcePage key="warehouses" resource="warehouses" />} />
    <Route path="/vendors" element={<ResourcePage key="vendors" resource="vendors" />} />
    <Route path="/orders" element={<ResourcePage key="orders" resource="orders" />} />
    <Route path="/shipments" element={<ResourcePage key="shipments" resource="shipments" />} />
    <Route path="/datasets" element={<Datasets />} />
    <Route path="/predictive" element={<ManagerDecisions key="forecast" mode="forecast" />} />
    <Route path="/replenishment" element={<ManagerDecisions key="review" mode="review" />} />
    <Route path="/stockouts" element={<OperationalInsights mode="alerts" />} />
    <Route path="/training" element={<TrainingGuide />} />
    <Route path="/training/model" element={<Predictive />} />
    <Route path="/research" element={<Research />} />
    <Route path="/insights" element={<OperationalInsights mode="insights" />} />
    <Route path="*" element={<Navigate to="/dashboard" replace />} />
  </Routes></Shell>
}

function App() {
  return <QueryClientProvider client={queryClient}>
    <ThemeProvider><AuthProvider><BrowserRouter><Workspace /><ContextHelp /></BrowserRouter></AuthProvider></ThemeProvider>
  </QueryClientProvider>
}

export default App
