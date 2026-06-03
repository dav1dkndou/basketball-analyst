import { useEffect, useState } from 'react'
import { Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import './App.css'
import './Vision.css'
import Vision from './Vision.jsx'
import DashboardPage from './pages/DashboardPage.jsx'
import AppFooter from './components/layout/AppFooter.jsx'
import AppNavbar from './components/layout/AppNavbar.jsx'
import { API_URL } from './config/api.js'
import { DEFAULT_RESEARCH_SCOPE, normalizeResearchScope } from './config/researchScope.js'

async function readJson(response) {
  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`)
  }
  return response.json()
}

function App() {
  const [apiStatus, setApiStatus] = useState('checking')
  const [researchScope, setResearchScope] = useState(DEFAULT_RESEARCH_SCOPE)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    const controller = new AbortController()

    const loadData = async () => {
      const [healthResult, scopeResult] = await Promise.allSettled([
        fetch(`${API_URL}/api/health`, { signal: controller.signal }).then(readJson),
        fetch(`${API_URL}/api/research-scope`, { signal: controller.signal }).then(readJson),
      ])

      if (healthResult.status === 'fulfilled') {
        setApiStatus(
          healthResult.value?.status === 'healthy'
            ? 'connected'
            : 'disconnected'
        )
      } else if (healthResult.reason?.name !== 'AbortError') {
        setApiStatus('disconnected')
      }

      if (scopeResult.status === 'fulfilled') {
        setResearchScope(normalizeResearchScope(scopeResult.value))
      }
    }

    loadData()

    return () => {
      controller.abort()
    }
  }, [])

  return (
    <div className="app">
      <AppNavbar
        apiStatus={apiStatus}
        pathname={location.pathname}
        onNavigateHome={() => navigate('/')}
      />

      <Routes>
        <Route path="/" element={<DashboardPage apiStatus={apiStatus} researchScope={researchScope} />} />
        <Route path="/analysis" element={<Vision researchScope={researchScope} />} />
      </Routes>

      <AppFooter />
    </div>
  )
}

export default App
