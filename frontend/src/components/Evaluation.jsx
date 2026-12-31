import { useState } from 'react'
import { api } from '../api.js'

export default function Evaluation() {
  const [questions, setQuestions] = useState(null)
  const [running, setRunning] = useState(false)
  const [summary, setSummary] = useState(null)
  const [error, setError] = useState('')

  async function loadQuestions() {
    setError('')
    try {
      setQuestions(await api.evalQuestions())
    } catch (e) {
      setError(e.message)
    }
  }

  async function runEval() {
    setRunning(true)
    setError('')
    try {
      const res = await api.runEvaluation()
      setSummary(res)
    } catch (e) {
      setError(e.message)
    } finally {
      setRunning(false)
    }
  }

  return (
    <div>
      <h2>Evaluation</h2>
      <p className="subtitle">
        Runs a bundled dataset of {questions?.length ?? 40} clearly-labelled synthetic
        questions through the retrieval and citation pipeline to measure citation accuracy.
      </p>
      <p className="warn">
        The dataset uses synthetic test fixtures, not real Indian law. These results are
        a framework demonstration and must not be claimed as real legal citation accuracy.
      </p>

      <div className="card">
        <div className="action-row">
          <button onClick={loadQuestions} disabled={running}>
            {questions ? 'Reload Questions' : 'Load Questions'}
          </button>
          <button onClick={runEval} disabled={running}>
            {running ? 'Running evaluation...' : 'Run Evaluation'}
          </button>
        </div>
        {error && <p className="error-text">{error}</p>}
        {running && <p className="muted">Evaluating each question through the pipeline...</p>}
      </div>

      {summary && (
        <>
          <div className="stats-grid">
            <div className="stat-card">
              <div className="stat-value">{summary.total_questions}</div>
              <div className="stat-label">Total Questions</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">{summary.processed}</div>
              <div className="stat-label">Processed</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">{summary.failed}</div>
              <div className="stat-label">Failed</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">{summary.refused}</div>
              <div className="stat-label">Refused</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">{summary.refusal_rate}%</div>
              <div className="stat-label">Refusal Rate</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">{summary.valid_citations}</div>
              <div className="stat-label">Valid Citations</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">{summary.invalid_citations}</div>
              <div className="stat-label">Invalid Citations</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">{summary.citation_accuracy}%</div>
              <div className="stat-label">Citation Accuracy</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">{summary.expected_section_coverage}%</div>
              <div className="stat-label">Expected-Section Coverage</div>
            </div>
          </div>

          {summary.disclaimer && (
            <div className="card warn-card">
              <strong>Note:</strong> {summary.disclaimer}
            </div>
          )}

          {summary.metrics_explanation && (
            <div className="card">
              <h3>Metric Explanations</h3>
              <ul className="metrics-list">
                {Object.entries(summary.metrics_explanation).map(([k, v]) => (
                  <li key={k}>
                    <strong>{k}:</strong> {v}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="card">
            <h3>Question Results</h3>
            {summary.failed === 0 ? (
              <p className="ok-text">All questions were processed successfully.</p>
            ) : (
              <p className="warn">{summary.failed} question(s) failed during processing.</p>
            )}
            {summary.refused > 0 && (
              <p className="warn">
                {summary.refused} question(s) were refused (insufficient supporting evidence).
              </p>
            )}
            <div className="eval-results">
              {summary.results.map((r) => (
                <div key={r.id} className={`eval-row ${r.correct ? 'pass' : 'fail'}`}>
                  <div className="eval-row-head">
                    <strong>Q{r.id}</strong>
                    <span className={`badge ${r.correct ? 'ok-badge-sm' : 'refused'}`}>
                      {r.correct ? 'Expected section found' : 'Expected section not found'}
                    </span>
                    {r.refused && <span className="badge refused">Refused</span>}
                    {r.error && <span className="badge retrieval none">Failed</span>}
                  </div>
                  <div className="muted">{r.question}</div>
                  <div className="eval-meta">
                    <span>Expected: {r.expected_document} · {r.expected_section}</span>
                    <span>Cited: {r.cited_sections.length ? r.cited_sections.join(' | ') : '(none)'}</span>
                    <span>
                      Valid {r.valid_citations} · Invalid {r.invalid_citations}
                    </span>
                  </div>
                  {r.error && <div className="error-text">{r.error}</div>}
                </div>
              ))}
            </div>
          </div>
        </>
      )}

      {!summary && questions && (
        <div className="card">
          <h3>Bundled Questions ({questions.length})</h3>
          <div className="eval-results">
            {questions.map((q) => (
              <div key={q.id} className="eval-row">
                <div className="eval-row-head">
                  <strong>Q{q.id}</strong>
                </div>
                <div>{q.question}</div>
                <div className="eval-meta">
                  <span>Expected: {q.expected_document} · {q.expected_section}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
