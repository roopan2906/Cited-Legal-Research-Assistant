import { useEffect, useState } from 'react'
import { api } from '../api.js'

function SectionNode({ section, onOpen, depth }) {
  const [open, setOpen] = useState(false)
  const [full, setFull] = useState(null)

  return (
    <li className="tree-node" style={{ marginLeft: depth * 16 }}>
      <div className="tree-row">
        <button
          className="tree-toggle"
          onClick={() => (section.body ? setOpen((o) => !o) : onOpen(section))}
          disabled={!section.body && !section.excerpt}
        >
          {section.body ? (open ? '▾' : '▸') : '•'}
        </button>
        <button className="tree-label" onClick={() => onOpen(section)}>
          <span className="tree-num">{section.section_number}</span>
          <span className="tree-heading">{section.heading}</span>
        </button>
      </div>
      {open && section.body && (
        <div className="tree-body">{section.body}</div>
      )}
    </li>
  )
}

function DocumentItem({ doc, onOpen }) {
  const [expanded, setExpanded] = useState(false)
  const [detail, setDetail] = useState(null)

  async function toggle() {
    const next = !expanded
    setExpanded(next)
    if (next && !detail) {
      const d = await api.documentDetail(doc.id)
      setDetail(d)
    }
  }

  return (
    <div className="card doc-card">
      <div className="doc-header">
        <div>
          <strong>{doc.title}</strong>
          <span className="badge doc-type">{doc.doc_type}</span>
        </div>
        <span className="muted">{doc.section_count} sections</span>
      </div>
      <div className="doc-meta muted">Source: {doc.source_file}</div>
      <button className="link-btn" onClick={toggle}>
        {expanded ? 'Collapse sections' : 'Expand section tree'}
      </button>
      {expanded && detail && (
        <ul className="section-tree">
          {detail.sections.map((s) => (
            <SectionNode key={s.id} section={s} depth={0} onOpen={onOpen} />
          ))}
        </ul>
      )}
    </div>
  )
}

export default function DocumentLibrary({ onOpenSection }) {
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [uploadMsg, setUploadMsg] = useState('')
  const [uploadErr, setUploadErr] = useState('')
  const [uploading, setUploading] = useState(false)

  async function load() {
    setLoading(true)
    try {
      setDocs(await api.documents())
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  async function handleUpload(e) {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    setUploadErr('')
    setUploadMsg('')
    try {
      const res = await api.uploadDocument(file)
      setUploadMsg(
        `Uploaded "${res.filename}" — ingested ${res.ingestion.sections_ingested} sections via ${res.ingestion.embedding_engine}.`
      )
      await load()
    } catch (err) {
      setUploadErr(err.message)
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  async function runSearch(e) {
    e.preventDefault()
    if (!search.trim()) {
      await load()
      return
    }
    try {
      const results = await api.searchDocuments(search.trim())
      const flat = results.map((r) => ({
        ...r.document,
        _searchSections: r.matched_sections,
      }))
      setDocs(flat)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <h2>Document Library</h2>
      <p className="subtitle">Upload legal documents and browse their extracted sections.</p>

      <div className="card">
        <div className="upload-row">
          <label className="file-label">
            <input type="file" accept=".txt,.md,.pdf,.html,.htm" onChange={handleUpload} disabled={uploading} />
            Upload document
          </label>
          <span className="muted">Supported: .txt, .md, .pdf, .html (max 25 MB)</span>
        </div>
        {uploading && <p className="muted">Ingesting and embedding...</p>}
        {uploadMsg && <p className="ok-text">{uploadMsg}</p>}
        {uploadErr && <p className="error-text">{uploadErr}</p>}
      </div>

      <div className="card">
        <form className="search-row" onSubmit={runSearch}>
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search documents and sections..."
          />
          <button type="submit" disabled={loading}>Search</button>
          {search && <button type="button" className="secondary" onClick={async () => { setSearch(''); await load() }}>Clear</button>}
        </form>
      </div>

      {error && <p className="error-text">{error}</p>}
      {loading ? (
        <p className="muted">Loading documents...</p>
      ) : docs.length === 0 ? (
        <p className="muted">No documents found. Upload a legal document to begin.</p>
      ) : (
        <div className="doc-list">
          {docs.map((doc) => (
            <DocumentItem key={doc.id} doc={doc} onOpen={onOpenSection} />
          ))}
        </div>
      )}
    </div>
  )
}
