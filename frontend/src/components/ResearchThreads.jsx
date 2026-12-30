import { useEffect, useState } from 'react'
import { api } from '../api.js'
import CitationCard, { AnswerCard } from './CitationCard.jsx'

export default function ResearchThreads({ activeThreadId, onThreadChange }) {
  const [threads, setThreads] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [newTitle, setNewTitle] = useState('')
  const [detail, setDetail] = useState(null)
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [noteMsg, setNoteMsg] = useState('')

  async function loadThreads() {
    setLoading(true)
    try {
      setThreads(await api.threads())
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadThreads()
  }, [])

  async function handleCreate(e) {
    e.preventDefault()
    if (!newTitle.trim()) return
    try {
      await api.createThread(newTitle.trim())
      setNewTitle('')
      await loadThreads()
    } catch (err) {
      setError(err.message)
    }
  }

  async function openThread(id) {
    try {
      setDetail(await api.thread(id))
      onThreadChange(id)
      setNoteMsg('')
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleAsk(e) {
    e.preventDefault()
    if (!question.trim() || !detail) return
    setAsking(true)
    try {
      const res = await api.askInThread(detail.id, question.trim())
      setQuestion('')
      setDetail(await api.thread(detail.id))
      await loadThreads()
    } catch (err) {
      setError(err.message)
    } finally {
      setAsking(false)
    }
  }

  async function togglePin(sectionId) {
    try {
      if (detail.pinned_sections.some((c) => c.section_id === sectionId)) {
        await api.unpinSection(detail.id, sectionId)
      } else {
        await api.pinSection(detail.id, sectionId)
      }
      setDetail(await api.thread(detail.id))
      await loadThreads()
    } catch (err) {
      setError(err.message)
    }
  }

  function exportNote() {
    window.open(`/api/threads/${detail.id}/export`, '_blank')
  }

  return (
    <div>
      <h2>Research Threads</h2>
      <p className="subtitle">Manage research matters, pin legal sections and export notes.</p>

      <div className="card">
        <form className="search-row" onSubmit={handleCreate}>
          <input
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="New research thread title..."
          />
          <button type="submit">Create Thread</button>
        </form>
        {error && <p className="error-text">{error}</p>}
      </div>

      <div className="threads-layout">
        <div className="card threads-sidebar">
          <h3>Threads</h3>
          {loading ? (
            <p className="muted">Loading...</p>
          ) : threads.length === 0 ? (
            <p className="muted">No research threads yet.</p>
          ) : (
            <ul className="thread-list">
              {threads.map((t) => (
                <li key={t.id}>
                  <button
                    className={`thread-item ${detail?.id === t.id ? 'active' : ''}`}
                    onClick={() => openThread(t.id)}
                  >
                    <strong>{t.title}</strong>
                    <span className="muted">
                      {t.answer_count} answers · {t.pinned_count} pinned
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="thread-detail">
          {!detail ? (
            <p className="muted">Select a research thread to view its questions, answers and pinned sections.</p>
          ) : (
            <>
              <div className="card">
                <div className="doc-header">
                  <h3 style={{ margin: 0 }}>{detail.title}</h3>
                  <button className="secondary" onClick={exportNote}>Export Research Note</button>
                </div>
                <div className="doc-meta muted">
                  Thread #{detail.id} · {detail.answers.length} answers · {detail.pinned_sections.length} pinned
                </div>

                <form className="ask-form" onSubmit={handleAsk} style={{ marginTop: '0.75rem' }}>
                  <textarea
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder="Ask a question within this research thread..."
                    disabled={asking}
                  />
                  <div className="ask-actions">
                    <span />
                    <button type="submit" disabled={asking || question.trim().length < 3}>
                      {asking ? 'Searching...' : 'Ask with Citations'}
                    </button>
                  </div>
                </form>
                {noteMsg && <p className="ok-text">{noteMsg}</p>}
              </div>

              {detail.answers.length === 0 && <p className="muted">No questions in this thread yet.</p>}
              {detail.answers.map((a) => (
                <AnswerCard
                  key={a.id}
                  item={{ ...a, retrieval_mode: 'hybrid' }}
                  onPinSection={{
                    onPin: (sectionId) => togglePin(sectionId),
                    pinned_ids: detail.pinned_sections.map((c) => c.section_id),
                  }}
                />
              ))}

              <div className="card">
                <h3>Pinned Sections</h3>
                {detail.pinned_sections.length === 0 ? (
                  <p className="muted">No sections pinned. Use “Pin” on a citation to save it here.</p>
                ) : (
                  <div className="citations-grid">
                    {detail.pinned_sections.map((cite) => (
                      <div key={cite.section_id} className="citation-box pinned">
                        <CitationCard cite={cite} />
                        <button className="link-btn danger" onClick={() => togglePin(cite.section_id)}>
                          Unpin
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
