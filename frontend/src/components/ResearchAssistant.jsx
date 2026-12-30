import { useState } from 'react'
import { api } from '../api.js'
import { AnswerCard } from './CitationCard.jsx'

export default function ResearchAssistant({ activeThreadId, onThreadChange }) {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [history, setHistory] = useState([])

  async function handleSubmit(e) {
    e.preventDefault()
    const trimmed = question.trim()
    if (!trimmed) return
    setLoading(true)
    setError('')
    try {
      const data = await api.ask(trimmed, activeThreadId)
      setHistory((prev) => [data, ...prev])
      setQuestion('')
      if (onThreadChange) onThreadChange(data.thread_id)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <h2>Research Assistant</h2>
      <p className="subtitle">
        {activeThreadId
          ? `Asking within research thread #${activeThreadId}`
          : 'Ask a legal question with verified citations. A research thread is created automatically.'}
      </p>

      <div className="card">
        <form className="ask-form" onSubmit={handleSubmit}>
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a legal research question (e.g., What does Section 43A cover regarding data protection?)"
            disabled={loading}
          />
          <div className="ask-actions">
            <span className="subtitle">
              {activeThreadId ? `Active Research Thread #${activeThreadId}` : 'A new research thread will be saved automatically'}
            </span>
            <button type="submit" disabled={loading || question.trim().length < 3}>
              {loading ? 'Searching...' : 'Ask with Citations'}
            </button>
          </div>
          {error && <p className="error-text">{error}</p>}
        </form>
      </div>

      {history.length === 0 && !loading && (
        <p className="muted">Your cited answers will appear here.</p>
      )}
      {history.map((item) => (
        <AnswerCard key={item.answer_id} item={item} />
      ))}
    </div>
  )
}
