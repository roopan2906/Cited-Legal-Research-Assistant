import { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function SectionModal({ section, onClose }) {
  const [full, setFull] = useState(section)
  const [loading, setLoading] = useState(!section.body)
  const [error, setError] = useState('')

  useEffect(() => {
    if (section.body) return
    setLoading(true)
    api
      .section(section.id)
      .then((data) => {
        setFull(data)
        setLoading(false)
      })
      .catch((e) => {
        setError(e.message)
        setLoading(false)
      })
  }, [section.id, section.body])

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>{full.citation_label || `Section ${section.section_number}`}</h3>
          <button className="secondary" onClick={onClose}>Close</button>
        </div>
        {error && <p className="error-text">{error}</p>}
        {loading ? (
          <p className="muted">Loading section...</p>
        ) : (
          <>
            <div className="modal-meta muted">
              {full.document_title} · {full.doc_type} · {full.section_number}
            </div>
            {full.heading && <h4>{full.heading}</h4>}
            <div className="modal-body">{full.body}</div>
          </>
        )}
      </div>
    </div>
  )
}
