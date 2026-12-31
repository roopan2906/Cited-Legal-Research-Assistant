import { useEffect, useState } from 'react'
import { api } from './api.js'
import Dashboard from './components/Dashboard.jsx'
import DocumentLibrary from './components/DocumentLibrary.jsx'
import ResearchAssistant from './components/ResearchAssistant.jsx'
import ResearchThreads from './components/ResearchThreads.jsx'
import Evaluation from './components/Evaluation.jsx'
import SectionModal from './components/SectionModal.jsx'

const NAV = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'library', label: 'Document Library' },
  { id: 'assistant', label: 'Research Assistant' },
  { id: 'threads', label: 'Research Threads' },
  { id: 'evaluation', label: 'Evaluation' },
]

export default function App() {
  const [view, setView] = useState('dashboard')
  const [health, setHealth] = useState(null)
  const [activeThreadId, setActiveThreadId] = useState(null)
  const [activeSection, setActiveSection] = useState(null)

  useEffect(() => {
    api
      .health()
      .then(setHealth)
      .catch(() => setHealth({ status: 'offline', documents: 0, sections: 0, gemini_configured: false }))
  }, [])

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-title">Cited Legal</div>
          <div className="brand-sub">Research Assistant</div>
        </div>
        <nav className="nav">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${view === item.id ? 'active' : ''}`}
              onClick={() => setView(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <div className="sidebar-status">
          {health
            ? `${health.documents} docs · ${health.sections} sections · ${
                health.gemini_configured ? 'Gemini Ready' : 'Extractive Mode'
              }`
            : 'Checking backend...'}
        </div>
      </aside>

      <main className="main">
        {view === 'dashboard' && <Dashboard onNavigate={setView} />}
        {view === 'library' && <DocumentLibrary onOpenSection={setActiveSection} />}
        {view === 'assistant' && (
          <ResearchAssistant activeThreadId={activeThreadId} onThreadChange={setActiveThreadId} />
        )}
        {view === 'threads' && (
          <ResearchThreads activeThreadId={activeThreadId} onThreadChange={setActiveThreadId} />
        )}
        {view === 'evaluation' && <Evaluation />}
      </main>

      {activeSection && <SectionModal section={activeSection} onClose={() => setActiveSection(null)} />}
    </div>
  )
}
