import { useEffect, useState } from 'react'
import { api } from '../api.js'

function StatCard({ label, value, sub }) {
  return (
    <div className="stat-card">
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  )
}

export default function Dashboard({ onNavigate }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.dashboard().then(setData).catch((e) => setError(e.message))
  }, [])

  if (error) return <p className="error-text">{error}</p>
  if (!data) return <p className="muted">Loading dashboard...</p>

  return (
    <div>
      <h2>Dashboard</h2>
      <p className="subtitle">Overview of the legal research corpus and research activity.</p>
      <div className="stats-grid">
        <StatCard label="Documents" value={data.documents} />
        <StatCard label="Legal Sections" value={data.sections} />
        <StatCard label="Chunks" value={data.chunks} />
        <StatCard label="Research Threads" value={data.threads} />
        <StatCard label="Saved Answers" value={data.answers} />
        <StatCard label="Pinned Sections" value={data.pinned} />
      </div>

      <div className="card retrieval-status">
        <h3>Retrieval Status</h3>
        <div className="kv-grid">
          <div>
            <strong>Embedding engine</strong>
            <span>{data.embedding_status}</span>
          </div>
          <div>
            <strong>Semantic retrieval</strong>
            <span>{data.semantic_enabled ? 'Enabled' : 'Unavailable'}</span>
          </div>
          <div>
            <strong>Gemini</strong>
            <span>{data.gemini_configured ? 'Configured' : 'Not configured (extractive mode)'}</span>
          </div>
        </div>
        {data.embedding_status !== 'minilm' && (
          <p className="warn">
            Offline lexical embedding fallback active (the semantic model host was not
            reachable). The system remains fully functional with hybrid/keyword retrieval.
          </p>
        )}
      </div>

      <div className="card">
        <h3>Quick Actions</h3>
        <div className="action-row">
          <button onClick={() => onNavigate('library')}>Browse Documents</button>
          <button onClick={() => onNavigate('assistant')}>Ask a Question</button>
          <button onClick={() => onNavigate('threads')}>Open Research Threads</button>
          <button onClick={() => onNavigate('evaluation')}>Run Evaluation</button>
        </div>
      </div>
    </div>
  )
}
