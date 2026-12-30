export default function CitationCard({ cite, showScore = false, score, onPin, pinned = false }) {
  return (
    <div className="citation-box">
      <div className="citation-label">{cite.citation_label}</div>
      {cite.heading && <div className="citation-heading">{cite.heading}</div>}
      <div className="citation-excerpt">{cite.excerpt}</div>
      {showScore && (
        <div className="citation-score">
          {cite.doc_type} · {cite.section_number} · relevance {Number(score || cite.score || 0).toFixed(3)}
        </div>
      )}
      {onPin && (
        <button className={`link-btn ${pinned ? 'pinned-action' : 'pin-action'}`} onClick={() => onPin(cite.section_id)}>
          {pinned ? 'Unpin' : 'Pin to thread'}
        </button>
      )}
    </div>
  )
}

export function AnswerCard({ item, onPinSection }) {
  const pinnedIds = onPinSection ? new Set(onPinSection.pinned_ids || []) : new Set()
  return (
    <article className={`card answer-card ${item.refused ? 'refused' : ''}`}>
      <div className="answer-meta">
        <strong>Q: {item.question}</strong>
        <div className="badges">
          <span className={`badge ${item.refused ? 'refused' : item.mode}`}>
            {item.refused ? 'Insufficient Evidence (Refused)' : item.mode === 'gemini' ? 'Gemini Cited' : 'Local Extractive'}
          </span>
          <span className={`badge retrieval ${item.retrieval_mode}`}>
            {item.retrieval_mode === 'hybrid'
              ? 'Hybrid (BM25 + Semantic)'
              : item.retrieval_mode === 'keyword-only'
              ? 'Keyword Only'
              : 'No Match'}
          </span>
        </div>
      </div>

      <div className="answer-body">{item.answer}</div>

      {item.embedding_status && (
        <div className="embed-status">
          Embedding engine: <code>{item.embedding_status}</code>
          {item.embedding_status !== 'minilm' && (
            <span className="warn"> · offline fallback (no network to model host)</span>
          )}
        </div>
      )}

      {item.refused && item.closest_sections && item.closest_sections.length > 0 && (
        <div>
          <strong style={{ fontSize: '0.88rem' }}>Closest Matching Sections (for context only)</strong>
          <div className="citations-grid">
            {item.closest_sections.map((sec) => (
              <CitationCard key={sec.section_id} cite={sec} showScore score={sec.score} />
            ))}
          </div>
        </div>
      )}

      {!item.refused && item.citations && item.citations.length > 0 && (
        <div>
          <strong style={{ fontSize: '0.88rem' }}>Verified Source Sections</strong>
          <div className="citations-grid">
            {item.citations.map((cite) => (
              <CitationCard
                key={cite.section_id}
                cite={cite}
                onPin={onPinSection?.onPin}
                pinned={pinnedIds.has(cite.section_id)}
              />
            ))}
          </div>
        </div>
      )}

      {!item.refused && (item.citations?.length ?? 0) === 0 && (
        <p className="warn">No verified citations were found for this answer.</p>
      )}
    </article>
  )
}
