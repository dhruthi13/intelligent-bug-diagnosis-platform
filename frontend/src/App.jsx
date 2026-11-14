import { useEffect, useMemo, useState } from 'react'
import './App.css'

const API_BASE = 'http://127.0.0.1:8000'

const defaultForm = {
  title: '',
  description: '',
  language: 'Python',
  project_name: 'Core Service',
  component: 'API',
  severity: 'medium',
  priority: 'medium',
  error_logs: '',
  stack_trace: '',
}

const navItems = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'submit', label: 'Submit Bug' },
  { id: 'history', label: 'Bug History' },
  { id: 'knowledge', label: 'Knowledge Base' },
  { id: 'search', label: 'Semantic Search' },
  { id: 'system', label: 'System Information' },
]

function App() {
  const [activePage, setActivePage] = useState('dashboard')
  const [bugs, setBugs] = useState([])
  const [form, setForm] = useState(defaultForm)
  const [loading, setLoading] = useState(false)
  const [stats, setStats] = useState({ record_count: 0 })
  const [searchQuery, setSearchQuery] = useState('Application crashes after many retries in the database pool.')
  const [searchResults, setSearchResults] = useState([])
  const [systemInfo, setSystemInfo] = useState({})
  const [notification, setNotification] = useState('')
  const [historyFilter, setHistoryFilter] = useState({ text: '', severity: '', status: '' })
  const [uploadedDataset, setUploadedDataset] = useState(null)

  useEffect(() => {
    loadBugs()
    loadKnowledgeStats()
    loadSystemInfo()
  }, [])

  const filteredBugs = useMemo(() => {
    return bugs.filter((bug) => {
      const matchesText = !historyFilter.text ||
        bug.title.toLowerCase().includes(historyFilter.text.toLowerCase()) ||
        bug.bug_id.toLowerCase().includes(historyFilter.text.toLowerCase())
      const matchesSeverity = !historyFilter.severity || bug.severity === historyFilter.severity
      const matchesStatus = !historyFilter.status || bug.status === historyFilter.status
      return matchesText && matchesSeverity && matchesStatus
    })
  }, [bugs, historyFilter])

  const showNotification = (message) => {
    setNotification(message)
    window.setTimeout(() => setNotification(''), 2500)
  }

  const loadBugs = async () => {
    const response = await fetch(`${API_BASE}/api/bugs`)
    if (response.ok) {
      const data = await response.json()
      setBugs(data)
    }
  }

  const loadKnowledgeStats = async () => {
    const response = await fetch(`${API_BASE}/api/knowledge-base/stats`)
    if (response.ok) {
      const data = await response.json()
      setStats(data)
    }
  }

  const loadSystemInfo = async () => {
    const response = await fetch(`${API_BASE}/api/system-info`)
    if (response.ok) {
      const data = await response.json()
      setSystemInfo(data)
    }
  }

  const handleInputChange = (event) => {
    const { name, value } = event.target
    setForm((previous) => ({ ...previous, [name]: value }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/bugs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      })
      const data = await response.json()
      if (!response.ok) {
        throw new Error(data.detail || 'Unable to submit bug report.')
      }
      setForm(defaultForm)
      await loadBugs()
      showNotification(`Bug ${data.bug_id} submitted successfully.`)
      setActivePage('history')
    } catch (error) {
      showNotification(error.message)
    } finally {
      setLoading(false)
    }
  }

  const handleFileUpload = async (event) => {
    const file = event.target.files?.[0]
    if (!file) return
    const data = new FormData()
    data.append('file', file)
    setLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/bugs/upload`, {
        method: 'POST',
        body: data,
      })
      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || 'Unable to upload file.')
      }
      await loadBugs()
      showNotification(`Uploaded file created ${result.bug_id}.`)
      setActivePage('history')
    } catch (error) {
      showNotification(error.message)
    } finally {
      setLoading(false)
    }
  }

  const handleDatasetImport = async () => {
    if (!uploadedDataset) {
      showNotification('Please select a CSV or JSON file to import.')
      return
    }
    setLoading(true)
    try {
      const formData = new FormData()
      formData.append('file', uploadedDataset)
      formData.append('file_format', uploadedDataset.name.toLowerCase().endsWith('.csv') ? 'csv' : 'json')
      const response = await fetch(`${API_BASE}/api/knowledge-base/import`, {
        method: 'POST',
        body: formData,
      })
      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || 'Unable to import dataset.')
      }
      await loadKnowledgeStats()
      showNotification(`Imported ${result.imported_records} records.`)
    } catch (error) {
      showNotification(error.message)
    } finally {
      setLoading(false)
    }
  }

  const handleSemanticSearch = async (event) => {
    event.preventDefault()
    setLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/knowledge-base/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: searchQuery, limit: 5 }),
      })
      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || 'Search failed.')
      }
      setSearchResults(result.results || [])
      if (!result.results || !result.results.length) {
        showNotification(result.message || 'No search results found.')
      }
    } catch (error) {
      showNotification(error.message)
    } finally {
      setLoading(false)
    }
  }

  const renderPage = () => {
    switch (activePage) {
      case 'submit':
        return (
          <section className="page-panel">
            <div className="section-header">
              <div>
                <p className="eyebrow">Bug intake</p>
                <h2>Submit a new bug report</h2>
              </div>
            </div>

            <form className="bug-form" onSubmit={handleSubmit}>
              <div className="form-grid">
                <label>
                  Bug title
                  <input name="title" value={form.title} onChange={handleInputChange} required />
                </label>
                <label>
                  Programming language
                  <input name="language" value={form.language} onChange={handleInputChange} />
                </label>
                <label>
                  Project or product
                  <input name="project_name" value={form.project_name} onChange={handleInputChange} />
                </label>
                <label>
                  Component
                  <input name="component" value={form.component} onChange={handleInputChange} />
                </label>
                <label>
                  Severity
                  <select name="severity" value={form.severity} onChange={handleInputChange}>
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                  </select>
                </label>
                <label>
                  Priority
                  <select name="priority" value={form.priority} onChange={handleInputChange}>
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </label>
                <label className="full-width">
                  Bug description
                  <textarea name="description" value={form.description} onChange={handleInputChange} rows="5" required />
                </label>
                <label className="full-width">
                  Error logs
                  <textarea name="error_logs" value={form.error_logs} onChange={handleInputChange} rows="4" />
                </label>
                <label className="full-width">
                  Stack trace
                  <textarea name="stack_trace" value={form.stack_trace} onChange={handleInputChange} rows="4" />
                </label>
              </div>

              <div className="upload-box">
                <label className="file-upload">
                  <input type="file" accept=".txt,.log,.json,.csv,.md" onChange={handleFileUpload} />
                  <span>Upload a file instead of typing</span>
                </label>
              </div>

              <div className="button-row">
                <button type="submit" className="primary-button" disabled={loading}>
                  {loading ? 'Submitting...' : 'Submit bug'}
                </button>
              </div>
            </form>
          </section>
        )
      case 'history':
        return (
          <section className="page-panel">
            <div className="section-header">
              <div>
                <p className="eyebrow">Bug list</p>
                <h2>Submitted bug reports</h2>
              </div>
            </div>

            <div className="filter-row">
              <input
                placeholder="Search by title or ID"
                value={historyFilter.text}
                onChange={(event) => setHistoryFilter((previous) => ({ ...previous, text: event.target.value }))}
              />
              <select value={historyFilter.severity} onChange={(event) => setHistoryFilter((previous) => ({ ...previous, severity: event.target.value }))}>
                <option value="">All severities</option>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
              <select value={historyFilter.status} onChange={(event) => setHistoryFilter((previous) => ({ ...previous, status: event.target.value }))}>
                <option value="">All statuses</option>
                <option value="new">New</option>
                <option value="in_progress">In progress</option>
                <option value="resolved">Resolved</option>
                <option value="closed">Closed</option>
              </select>
            </div>

            <div className="bug-list">
              {filteredBugs.length === 0 ? (
                <div className="empty-state">No bug reports match the current filters.</div>
              ) : (
                filteredBugs.map((bug) => (
                  <article key={bug.bug_id} className="bug-card">
                    <div className="bug-card-header">
                      <div>
                        <span className="bug-id">{bug.bug_id}</span>
                        <h3>{bug.title}</h3>
                      </div>
                      <span className={`pill severity-${bug.severity}`}>{bug.severity}</span>
                    </div>
                    <p>{bug.description}</p>
                    <div className="meta-row">
                      <span>{bug.project_name}</span>
                      <span>{bug.component}</span>
                      <span>{bug.status}</span>
                    </div>
                  </article>
                ))
              )}
            </div>
          </section>
        )
      case 'knowledge':
        return (
          <section className="page-panel">
            <div className="section-header">
              <div>
                <p className="eyebrow">Historical knowledge base</p>
                <h2>Import and index bug datasets</h2>
              </div>
            </div>

            <div className="knowledge-box">
              <label className="file-upload upload-wide">
                <input type="file" accept=".csv,.json" onChange={(event) => setUploadedDataset(event.target.files?.[0] || null)} />
                <span>{uploadedDataset ? uploadedDataset.name : 'Choose CSV or JSON file'}</span>
              </label>
              <button className="primary-button" onClick={handleDatasetImport} disabled={loading || !uploadedDataset}>
                Import dataset
              </button>
            </div>

            <div className="stats-grid">
              <div className="stat-card">
                <span className="stat-label">Indexed records</span>
                <strong>{stats.record_count || 0}</strong>
              </div>
              <div className="stat-card">
                <span className="stat-label">Collection</span>
                <strong>{stats.collection_name || 'historical_bug_reports'}</strong>
              </div>
            </div>
          </section>
        )
      case 'search':
        return (
          <section className="page-panel">
            <div className="section-header">
              <div>
                <p className="eyebrow">Semantic retrieval</p>
                <h2>Search similar historical defects</h2>
              </div>
            </div>

            <form onSubmit={handleSemanticSearch} className="search-form">
              <textarea
                rows="5"
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
              />
              <button type="submit" className="primary-button" disabled={loading}>
                {loading ? 'Searching...' : 'Run semantic search'}
              </button>
            </form>

            <div className="results-list">
              {searchResults.length === 0 ? (
                <div className="empty-state">No historical results yet. Import a dataset before running a semantic search.</div>
              ) : (
                searchResults.map((result) => (
                  <article key={result.bug_id} className="result-card">
                    <div className="result-header">
                      <h3>{result.title}</h3>
                      <span className="score-pill">{result.similarity_score}</span>
                    </div>
                    <p>{result.description}</p>
                    <div className="result-meta">
                      <span>ID: {result.bug_id}</span>
                      <span>Resolution: {result.resolution}</span>
                    </div>
                  </article>
                ))
              )}
            </div>
          </section>
        )
      case 'system':
        return (
          <section className="page-panel">
            <div className="section-header">
              <div>
                <p className="eyebrow">Platform details</p>
                <h2>System information</h2>
              </div>
            </div>

            <div className="info-grid">
              <div className="info-card">
                <span className="info-label">Project</span>
                <strong>{systemInfo.project || 'Intelligent Bug Diagnosis Platform'}</strong>
              </div>
              <div className="info-card">
                <span className="info-label">Phase</span>
                <strong>{systemInfo.phase || 'Milestone 1'}</strong>
              </div>
              <div className="info-card">
                <span className="info-label">Database</span>
                <strong>{systemInfo.database || 'SQLite'}</strong>
              </div>
              <div className="info-card">
                <span className="info-label">Vector store</span>
                <strong>{systemInfo.vector_store || 'ChromaDB'}</strong>
              </div>
            </div>
          </section>
        )
      default:
        return (
          <section className="page-panel">
            <div className="section-header">
              <div>
                <p className="eyebrow">Overview</p>
                <h2>Project dashboard</h2>
              </div>
            </div>

            <div className="stats-grid">
              <div className="stat-card accent">
                <span className="stat-label">Total bug reports</span>
                <strong>{bugs.length}</strong>
              </div>
              <div className="stat-card accent">
                <span className="stat-label">Historical records</span>
                <strong>{stats.record_count || 0}</strong>
              </div>
              <div className="stat-card accent">
                <span className="stat-label">Open issues</span>
                <strong>{bugs.filter((bug) => bug.status !== 'resolved' && bug.status !== 'closed').length}</strong>
              </div>
            </div>

            <div className="recent-box">
              <h3>Recent submissions</h3>
              {bugs.slice(0, 4).map((bug) => (
                <div key={bug.bug_id} className="recent-item">
                  <span>{bug.bug_id}</span>
                  <strong>{bug.title}</strong>
                  <small>{bug.severity}</small>
                </div>
              ))}
            </div>
          </section>
        )
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-mark">IB</div>
          <div>
            <h1>Bug Diagnosis</h1>
            <p>Milestone 1</p>
          </div>
        </div>

        <nav className="nav-menu">
          {navItems.map((item) => (
            <button
              key={item.id}
              type="button"
              className={activePage === item.id ? 'nav-button active' : 'nav-button'}
              onClick={() => setActivePage(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <p>Local-first architecture</p>
          <span>SQLite + ChromaDB + semantic search</span>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <div>
            <p className="eyebrow">Project overview</p>
            <h2>Intelligent Bug Diagnosis Platform</h2>
          </div>
          <button type="button" className="primary-button" onClick={() => setActivePage('submit')}>
            New bug report
          </button>
        </header>

        {notification && <div className="notification">{notification}</div>}

        {renderPage()}
      </main>
    </div>
  )
}

export default App
