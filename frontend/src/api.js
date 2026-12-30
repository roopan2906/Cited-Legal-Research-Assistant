// Thin API helper for the Cited Legal Research Assistant backend.

async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}))
    throw new Error(errBody.detail || `Request failed (${res.status})`)
  }
  const ct = res.headers.get('content-type') || ''
  return ct.includes('application/json') ? res.json() : res.text()
}

export const api = {
  health: () => request('/api/health'),
  dashboard: () => request('/api/dashboard'),

  documents: () => request('/api/documents'),
  documentDetail: (id) => request(`/api/documents/${id}`),
  searchDocuments: (q) => request(`/api/documents/search?q=${encodeURIComponent(q)}`),
  uploadDocument: (file) => {
    const form = new FormData()
    form.append('file', file)
    return fetch('/api/documents/upload', { method: 'POST', body: form }).then(async (res) => {
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}))
        throw new Error(errBody.detail || `Upload failed (${res.status})`)
      }
      return res.json()
    })
  },
  section: (id) => request(`/api/sections/${id}`),

  ask: (question, threadId = null) =>
    request('/api/ask', {
      method: 'POST',
      body: JSON.stringify({ question, thread_id: threadId }),
    }),

  threads: () => request('/api/threads'),
  createThread: (title) =>
    request('/api/threads', { method: 'POST', body: JSON.stringify({ title }) }),
  thread: (id) => request(`/api/threads/${id}`),
  updateThread: (id, title) =>
    request(`/api/threads/${id}`, { method: 'PATCH', body: JSON.stringify({ title }) }),
  askInThread: (id, question) =>
    request(`/api/threads/${id}/ask`, {
      method: 'POST',
      body: JSON.stringify({ question }),
    }),
  pinSection: (threadId, sectionId) =>
    request(`/api/threads/${threadId}/pin`, {
      method: 'POST',
      body: JSON.stringify({ section_id: sectionId }),
    }),
  unpinSection: (threadId, sectionId) =>
    request(`/api/threads/${threadId}/unpin`, {
      method: 'POST',
      body: JSON.stringify({ section_id: sectionId }),
    }),
  pinnedSections: (threadId) => request(`/api/threads/${threadId}/pinned`),

  evalQuestions: () => request('/api/evaluation/questions'),
  runEvaluation: () => request('/api/evaluation/run', { method: 'POST' }),
}
