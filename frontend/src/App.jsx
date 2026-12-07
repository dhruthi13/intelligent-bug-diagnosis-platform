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
  { id: 'dashboard', label: 'Dashboard', icon: 'grid' },
  { id: 'submit', label: 'Paste Bug Report', icon: 'plus' },
  { id: 'history', label: 'Bug History', icon: 'inbox' },
  { id: 'codefix', label: 'Code Fix & Diff', icon: 'file' },
  { id: 'council', label: 'LLM Council Arena', icon: 'sparkles' },
  { id: 'knowledge', label: 'Knowledge Base', icon: 'database' },
  { id: 'search', label: 'Semantic Search', icon: 'search' },
  { id: 'system', label: 'System Information', icon: 'settings' },
]

const pageTitles = {
  dashboard: 'Overview',
  submit: 'Paste Bug Report',
  history: 'Bug history',
  codefix: 'Code Fix & Diff (Before/After)',
  council: 'Multi-LLM Council & Evaluation Arena',
  knowledge: 'Knowledge base',
  search: 'Semantic search',
  system: 'System information',
}

function Icon({ name, size = 20, className = '' }) {
  const paths = {
    grid: <><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /></>,
    plus: <><path d="M12 5v14" /><path d="M5 12h14" /></>,
    inbox: <><path d="M4 4h16l1 11h-5l-2 3h-4l-2-3H3L4 4Z" /><path d="M3 15h5l2 3h4l2-3h5" /></>,
    database: <><ellipse cx="12" cy="5" rx="8" ry="3" /><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5" /><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" /></>,
    search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 4.5 4.5" /></>,
    settings: <><circle cx="12" cy="12" r="3" /><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.7a8 8 0 0 1-1.7 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.8-1l-1.6.7-1.4-2.4L7 15a8 8 0 0 1 0-2l-1.4-1.1L7 9.5l1.7.7a8 8 0 0 1 1.7-1l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.8 1l1.6-.7 1.4 2.4L19.4 13a8 8 0 0 1 0 2Z" /></>,
    bug: <><path d="M8 9h8a3 3 0 0 1 3 3v4a5 5 0 0 1-10 0v-4a3 3 0 0 1 3-3Z" /><path d="M10 9V7a2 2 0 0 1 4 0v2M5 13h4m6 0h4M5 18h4m6 0h4M7 6l2 2m8-2-2 2" /></>,
    activity: <><path d="M3 12h4l3-8 4 16 3-8h4" /></>,
    alert: <><path d="m12 3 9 16H3L12 3Z" /><path d="M12 9v4m0 3h.01" /></>,
    check: <><path d="m5 12 4 4L19 6" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    upload: <><path d="M12 16V4m-5 5 5-5 5 5" /><path d="M4 16v4h16v-4" /></>,
    arrow: <><path d="M5 12h14m-6-6 6 6-6 6" /></>,
    close: <><path d="m6 6 12 12M18 6 6 18" /></>,
    file: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" /><path d="M14 2v6h6M8 13h8m-8 4h8" /></>,
    sparkles: <><path d="m12 3 1.7 5.3L19 10l-5.3 1.7L12 17l-1.7-5.3L5 10l5.3-1.7L12 3Z" /><path d="m19 14 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14Z" /></>,
    menu: <><path d="M4 6h16M4 12h16M4 18h16" /></>,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5Z" /><path d="m3 12 9 5 9-5M3 16l9 5 9-5" /></>,
  }

  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name] || paths.bug}
    </svg>
  )
}

function formatDate(value) {
  if (!value) return 'Recently'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? 'Recently'
    : date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

function App() {
  const [activePage, setActivePage] = useState('dashboard')
  const [bugs, setBugs] = useState([])
  const [form, setForm] = useState(defaultForm)
  const [loading, setLoading] = useState(false)
  const [stats, setStats] = useState({ record_count: 0 })
  const [searchQuery, setSearchQuery] = useState('Application crashes after many retries in the database pool.')
  const [searchResults, setSearchResults] = useState([])
  const [hasSearched, setHasSearched] = useState(false)
  const [systemInfo, setSystemInfo] = useState({})
  const [notification, setNotification] = useState(null)
  const [historyFilter, setHistoryFilter] = useState({ text: '', severity: '', status: '' })
  const [uploadedDataset, setUploadedDataset] = useState(null)
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [codeFixTab, setCodeFixTab] = useState('preset')
  const [presets, setPresets] = useState([])
  const [selectedPreset, setSelectedPreset] = useState('')
  const [codeFixForm, setCodeFixForm] = useState({
    title: '',
    language: 'Python',
    description: '',
    original_code: '',
    error_message: '',
    stack_trace: '',
    affected_file: '',
    line_number: '',
    expected_behavior: '',
  })
  const [codeFixResult, setCodeFixResult] = useState(null)
  const [codeView, setCodeView] = useState('split')
  const [submittedBugId, setSubmittedBugId] = useState('')
  const [submittedForFix, setSubmittedForFix] = useState([])
  const [providers, setProviders] = useState({})
  const [selectedProviders, setSelectedProviders] = useState([])
  const [councilForm, setCouncilForm] = useState({
    title: '',
    description: '',
    language: 'Python',
    original_code: '',
    error_message: '',
    stack_trace: '',
    affected_file: '',
  })
  const [evaluation, setEvaluation] = useState(null)
  const [providerConfig, setProviderConfig] = useState({ provider: 'ollama', api_key: '', base_url: 'http://127.0.0.1:11434', model: 'llama3', enabled: true })

  const filteredBugs = useMemo(() => bugs.filter((bug) => {
    const query = historyFilter.text.toLowerCase()
    const matchesText = !query ||
      bug.title.toLowerCase().includes(query) ||
      bug.bug_id.toLowerCase().includes(query)
    const matchesSeverity = !historyFilter.severity || bug.severity === historyFilter.severity
    const matchesStatus = !historyFilter.status || bug.status === historyFilter.status
    return matchesText && matchesSeverity && matchesStatus
  }), [bugs, historyFilter])

  const severityCounts = useMemo(() => bugs.reduce((counts, bug) => {
    const severity = (bug.severity || 'unknown').toLowerCase()
    counts[severity] = (counts[severity] || 0) + 1
    return counts
  }, {}), [bugs])

  const showNotification = (message, type = 'success') => {
    setNotification({ message, type })
    window.setTimeout(() => setNotification(null), 3600)
  }

  const loadBugs = async () => {
    const response = await fetch(`${API_BASE}/api/bugs`)
    if (response.ok) setBugs(await response.json())
  }

  const loadKnowledgeStats = async () => {
    const response = await fetch(`${API_BASE}/api/knowledge-base/stats`)
    if (response.ok) setStats(await response.json())
  }

  useEffect(() => {
    let active = true
    const loadInitialData = async () => {
      const [bugsResponse, statsResponse, systemResponse, presetsResponse, submittedFixResponse, providersResponse] = await Promise.all([
        fetch(`${API_BASE}/api/bugs`),
        fetch(`${API_BASE}/api/knowledge-base/stats`),
        fetch(`${API_BASE}/api/system-info`),
        fetch(`${API_BASE}/api/code-fix/presets`),
        fetch(`${API_BASE}/api/code-fix/submitted-bugs`),
        fetch(`${API_BASE}/api/llm/providers`),
      ])
      if (!active) return
      if (bugsResponse.ok) setBugs(await bugsResponse.json())
      if (statsResponse.ok) setStats(await statsResponse.json())
      if (systemResponse.ok) setSystemInfo(await systemResponse.json())
      if (presetsResponse.ok) setPresets((await presetsResponse.json()).presets || [])
      if (submittedFixResponse.ok) setSubmittedForFix(await submittedFixResponse.json())
      if (providersResponse.ok) setProviders((await providersResponse.json()).providers || {})
    }
    loadInitialData()
    return () => { active = false }
  }, [])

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
      if (!response.ok) throw new Error(data.detail || 'Unable to submit bug report.')
      setForm(defaultForm)
      await loadBugs()
      showNotification(`Bug ${data.bug_id} submitted successfully.`)
      setActivePage('history')
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleBugFile = async (file) => {
    if (!file) return
    const data = new FormData()
    data.append('file', file)
    setLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/bugs/upload`, { method: 'POST', body: data })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to upload file.')
      await loadBugs()
      showNotification(`Uploaded file created ${result.bug_id}.`)
      setActivePage('history')
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleFileUpload = (event) => handleBugFile(event.target.files?.[0])

  const handleDatasetImport = async () => {
    if (!uploadedDataset) {
      showNotification('Please select a CSV or JSON file to import.', 'error')
      return
    }
    setLoading(true)
    try {
      const formData = new FormData()
      formData.append('file', uploadedDataset)
      formData.append('file_format', uploadedDataset.name.toLowerCase().endsWith('.csv') ? 'csv' : 'json')
      const response = await fetch(`${API_BASE}/api/knowledge-base/import`, { method: 'POST', body: formData })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to import dataset.')
      await loadKnowledgeStats()
      showNotification(`Imported ${result.imported_records} records.`)
    } catch (error) {
      showNotification(error.message, 'error')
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
      if (!response.ok) throw new Error(result.detail || 'Search failed.')
      setSearchResults(result.results || [])
      setHasSearched(true)
      if (!result.results || !result.results.length) showNotification(result.message || 'No search results found.')
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const navigate = (page) => {
    setActivePage(page)
    setMobileNavOpen(false)
  }

  const selectPreset = (presetId) => {
    setSelectedPreset(presetId)
    const preset = presets.find((item) => item.id === presetId)
    if (!preset) return
    setCodeFixForm((previous) => ({
      ...previous,
      title: preset.title,
      language: preset.language,
      description: preset.description,
      original_code: preset.original_code,
      error_message: preset.defect_type,
    }))
  }

  const generateCodeFix = async (payload = codeFixForm) => {
    setLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/code-fix/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...payload,
          line_number: payload.line_number ? Number(payload.line_number) : null,
          preset_id: selectedPreset || null,
        }),
      })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to generate the code fix.')
      setCodeFixResult(result)
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const selectSubmittedBugForFix = (bugId) => {
    setSubmittedBugId(bugId)
    const bug = submittedForFix.find((item) => item.bug_id === bugId)
    if (!bug) return
    setCodeFixForm((previous) => ({
      ...previous,
      title: bug.title,
      language: bug.language || 'Unknown',
      description: bug.description,
      error_message: bug.log_analysis?.error_message || '',
      stack_trace: bug.stack_trace || '',
      affected_file: bug.log_analysis?.failure_point?.file_name || '',
      line_number: bug.log_analysis?.failure_point?.line_number || '',
    }))
  }

  const copyFixedCode = async () => {
    if (!codeFixResult?.corrected_code) return
    await navigator.clipboard.writeText(codeFixResult.corrected_code)
    showNotification('Fixed code copied.')
  }

  const downloadFixedCode = () => {
    if (!codeFixResult?.corrected_code) return
    const extensions = { Python: 'py', Java: 'java', JavaScript: 'js', TypeScript: 'ts', C: 'c', 'C++': 'cpp', 'C#': 'cs', SQL: 'sql' }
    const blob = new Blob([codeFixResult.corrected_code], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `proposed-fix.${extensions[codeFixResult.language] || 'txt'}`
    anchor.click()
    URL.revokeObjectURL(url)
  }

  const runCouncilEvaluation = async (event) => {
    event.preventDefault()
    if (!selectedProviders.length) {
      showNotification('Select at least one provider.', 'error')
      return
    }
    setLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/llm/evaluate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...councilForm, providers: selectedProviders }),
      })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to run the council evaluation.')
      setEvaluation(result)
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const renderAnalysis = (bug) => (
    <div className="analysis-box">
      <div className="analysis-heading">
        <div className="analysis-icon"><Icon name="sparkles" size={17} /></div>
        <div>
          <strong>AI analysis</strong>
          <span className={`analysis-status status-${bug.analysis_status || 'pending'}`}>
            {bug.analysis_status || 'pending'}
          </span>
        </div>
      </div>
      <div className="analysis-columns">
        <section className="analysis-section">
          <div className="analysis-section-title"><Icon name="activity" size={16} /><h4>Triage analysis</h4></div>
          {bug.triage_analysis ? (
            <>
              <div className="analysis-facts">
                <span><small>Severity</small><b className={`severity-text severity-text-${bug.triage_analysis.severity}`}>{bug.triage_analysis.severity}</b></span>
                <span><small>Priority</small><b>{bug.triage_analysis.priority}</b></span>
                <span><small>Component</small><b>{bug.triage_analysis.affected_component}</b></span>
                <span><small>Confidence</small><b>{Math.round((bug.triage_analysis.confidence_score || 0) * 100)}%</b></span>
              </div>
              <p className="analysis-reasoning">{bug.triage_analysis.reasoning || 'No reasoning available.'}</p>
            </>
          ) : <p className="muted-copy">Triage analysis is not available for this report.</p>}
        </section>
        <section className="analysis-section">
          <div className="analysis-section-title"><Icon name="layers" size={16} /><h4>Log analysis</h4></div>
          {bug.log_analysis ? (
            <div className="log-facts">
              <span><small>Exception</small><b>{bug.log_analysis.exception_type || 'Not detected'}</b></span>
              <span><small>Error message</small><b>{bug.log_analysis.error_message || 'Not detected'}</b></span>
              <span>
                <small>Failure point</small>
                <b>{[
                  bug.log_analysis.failure_point?.file_name,
                  bug.log_analysis.failure_point?.class_name,
                  bug.log_analysis.failure_point?.method_name,
                  bug.log_analysis.failure_point?.line_number ? `line ${bug.log_analysis.failure_point.line_number}` : null,
                ].filter(Boolean).join(' · ') || 'Not detected'}</b>
              </span>
              <span><small>Affected code path</small><b>{bug.log_analysis.affected_code_path?.join('  →  ') || 'Not detected'}</b></span>
            </div>
          ) : <p className="muted-copy">Log analysis is not available for this report.</p>}
        </section>
      </div>
      <div className="analysis-columns milestone-three-columns">
        <section className="analysis-section">
          <div className="analysis-section-title"><Icon name="bug" size={16} /><h4>Root cause analysis</h4></div>
          {bug.root_cause_analysis ? (
            <>
              <div className="analysis-status-row">
                <span className={`analysis-status status-${bug.root_cause_analysis.status || 'completed'}`}>{(bug.root_cause_analysis.status || 'completed').replaceAll('_', ' ')}</span>
                <span className="metric-chip">Confidence {Math.round((bug.root_cause_analysis.confidence_score || 0) * 100)}%</span>
              </div>
              <p className="analysis-reasoning">{bug.root_cause_analysis.explanation}</p>
              {bug.root_cause_analysis.root_cause_hypotheses?.length ? (
                <div className="finding-list">
                  {bug.root_cause_analysis.root_cause_hypotheses.map((item, index) => (
                    <article className="finding-item" key={`${item.hypothesis}-${index}`}>
                      <strong>{item.hypothesis}</strong>
                      <p>{item.explanation}</p>
                      <small>Hypothesis confidence: {Math.round((item.confidence_score || 0) * 100)}%</small>
                    </article>
                  ))}
                </div>
              ) : <p className="muted-copy">No confirmed root cause hypotheses are available.</p>}
              {bug.root_cause_analysis.historical_bug_ids?.length > 0 && (
                <div className="reference-row"><span>Historical references</span>{bug.root_cause_analysis.historical_bug_ids.map((id) => <code key={id}>{id}</code>)}</div>
              )}
            </>
          ) : <p className="muted-copy">Root cause analysis is not available.</p>}
        </section>
        <section className="analysis-section">
          <div className="analysis-section-title"><Icon name="search" size={16} /><h4>Duplicate detection</h4></div>
          {bug.duplicate_detection ? (
            <>
              <div className="analysis-status-row">
                <span className={`analysis-status status-${bug.duplicate_detection.is_duplicate ? 'completed' : 'partial'}`}>{bug.duplicate_detection.duplicate_status}</span>
                <span className="metric-chip">{Math.round((bug.duplicate_detection.similarity_score || 0) * 100)}% top match</span>
              </div>
              <p className="analysis-reasoning">{bug.duplicate_detection.explanation}</p>
              {bug.duplicate_detection.matching_bugs?.length ? (
                <div className="finding-list">
                  {bug.duplicate_detection.matching_bugs.map((item) => (
                    <article className="finding-item" key={item.bug_id}>
                      <div className="finding-heading"><strong>{item.title || item.bug_id}</strong><span>{Math.round((item.similarity_score || 0) * 100)}%</span></div>
                      <code>{item.bug_id}</code>
                      {item.description && <p>{item.description}</p>}
                      {item.historical_resolution && <small>Resolution: {item.historical_resolution}</small>}
                    </article>
                  ))}
                </div>
              ) : <p className="muted-copy">No significant historical or submitted duplicate match was found.</p>}
            </>
          ) : <p className="muted-copy">Duplicate detection is not available.</p>}
        </section>
      </div>
      <section className="analysis-section remediation-section">
        <div className="analysis-section-title"><Icon name="sparkles" size={16} /><h4>Remediation recommendations</h4></div>
        {bug.remediation ? (
          <>
            <div className="analysis-status-row">
              <span className={`analysis-status status-${bug.remediation.status || 'completed'}`}>{(bug.remediation.status || 'completed').replaceAll('_', ' ')}</span>
              <span className="metric-chip">Confidence {Math.round((bug.remediation.confidence_score || 0) * 100)}%</span>
            </div>
            {bug.remediation.recommendations?.length ? (
              <div className="recommendation-list">
                {bug.remediation.recommendations.map((item, index) => (
                  <article className="recommendation-item" key={`${item.recommendation_description}-${index}`}>
                    <div className="recommendation-heading"><strong>{item.recommendation_description}</strong><span className="evidence-badge">{(item.evidence_type || 'agent_generated_reasoning').replaceAll('_', ' ')}</span></div>
                    <p><b>Implementation:</b> {item.implementation_guidance}</p>
                    {item.supporting_historical_bugs?.length > 0 && <div className="reference-row"><span>Supports</span>{item.supporting_historical_bugs.map((id) => <code key={id}>{id}</code>)}</div>}
                    {item.validation_steps?.length > 0 && <div className="validation-list"><b>Validation</b><ul>{item.validation_steps.map((step) => <li key={step}>{step}</li>)}</ul></div>}
                    <small>Recommendation confidence: {Math.round((item.confidence_score || 0) * 100)}%</small>
                  </article>
                ))}
              </div>
            ) : <p className="muted-copy">No remediation recommendation is available.</p>}
          </>
        ) : <p className="muted-copy">Remediation analysis is not available.</p>}
        {bug.agent_failures?.length > 0 && (
          <div className="failure-callout"><Icon name="alert" size={16} /><span><b>Agent failures:</b> {bug.agent_failures.map((failure) => `${failure.agent}: ${failure.error}`).join('; ')}</span></div>
        )}
      </section>
    </div>
  )

  const renderDashboard = () => {
    const openIssues = bugs.filter((bug) => !['resolved', 'closed'].includes((bug.status || '').toLowerCase())).length
    const recentBugs = bugs.slice(0, 5)
    const severityOrder = ['critical', 'high', 'medium', 'low']

    return (
      <>
        <section className="welcome-panel">
          <div className="welcome-copy">
            <span className="welcome-kicker"><span className="live-dot" /> BUG OPERATIONS</span>
            <h2>Good day. Let’s get your bugs under control.</h2>
            <p>A clear view of incoming issues, automated analysis, and your historical knowledge.</p>
            <button type="button" className="button button-light" onClick={() => navigate('submit')}>
              Create a bug report <Icon name="arrow" size={17} />
            </button>
          </div>
          <div className="welcome-art" aria-hidden="true">
            <div className="orbit orbit-one" /><div className="orbit orbit-two" />
            <div className="art-tile"><Icon name="bug" size={54} /></div>
            <span className="art-dot dot-one" /><span className="art-dot dot-two" />
          </div>
        </section>

        <div className="stat-grid">
          <article className="stat-card">
            <div className="stat-card-top"><span className="stat-icon blue"><Icon name="bug" /></span><span className="stat-caption">ALL TIME</span></div>
            <span className="stat-label">Total bug reports</span><strong>{bugs.length}</strong>
            <span className="stat-foot">Reports submitted to the platform</span>
          </article>
          <article className="stat-card">
            <div className="stat-card-top"><span className="stat-icon violet"><Icon name="database" /></span><span className="stat-caption">KNOWLEDGE BASE</span></div>
            <span className="stat-label">Historical records</span><strong>{stats.record_count || 0}</strong>
            <span className="stat-foot">{stats.collection_name || 'Indexed defect records'}</span>
          </article>
          <article className="stat-card">
            <div className="stat-card-top"><span className="stat-icon amber"><Icon name="alert" /></span><span className="stat-caption">NEEDS ATTENTION</span></div>
            <span className="stat-label">Open issues</span><strong>{openIssues}</strong>
            <span className="stat-foot">Not marked resolved or closed</span>
          </article>
        </div>

        <div className="dashboard-lower">
          <section className="content-card recent-card">
            <div className="card-heading">
              <div><span className="eyebrow">LATEST ACTIVITY</span><h3>Recent submissions</h3></div>
              <button type="button" className="text-button" onClick={() => navigate('history')}>View all <Icon name="arrow" size={15} /></button>
            </div>
            {recentBugs.length ? (
              <div className="recent-list">
                {recentBugs.map((bug) => (
                  <article className="recent-row" key={bug.bug_id}>
                    <span className={`recent-symbol severity-bg-${bug.severity || 'unknown'}`}><Icon name="bug" size={16} /></span>
                    <div className="recent-main"><strong>{bug.title}</strong><span>{bug.bug_id} <i /> {bug.component || bug.project_name || 'Unassigned'}</span></div>
                    <div className="recent-end"><span className={`severity-badge severity-${bug.severity || 'unknown'}`}>{bug.severity || 'Unknown'}</span><small>{formatDate(bug.created_at)}</small></div>
                  </article>
                ))}
              </div>
            ) : (
              <div className="empty-state compact-empty"><span className="empty-icon"><Icon name="inbox" size={22} /></span><strong>No bug reports yet</strong><p>Submit your first issue to see activity here.</p><button className="text-button" onClick={() => navigate('submit')}>Submit a bug <Icon name="arrow" size={15} /></button></div>
            )}
          </section>

          <section className="content-card severity-card">
            <div className="card-heading"><div><span className="eyebrow">ISSUE BREAKDOWN</span><h3>By severity</h3></div><span className="small-total">{bugs.length} total</span></div>
            {bugs.length ? (
              <div className="severity-breakdown">
                {severityOrder.map((severity) => {
                  const count = severityCounts[severity] || 0
                  const percent = bugs.length ? (count / bugs.length) * 100 : 0
                  return <div className="severity-row" key={severity}><div className="severity-row-label"><span className={`severity-dot ${severity}`} /><span>{severity}</span><b>{count}</b></div><div className="severity-track"><span className={`severity-fill ${severity}`} style={{ width: `${percent}%` }} /></div></div>
                })}
              </div>
            ) : <div className="empty-state mini-empty">Severity breakdown appears when bug reports are submitted.</div>}
            <div className="severity-note"><Icon name="activity" size={16} /><span>Based on your submitted bug reports</span></div>
          </section>
        </div>
      </>
    )
  }

  const renderSubmit = () => (
    <section className="content-card page-content">
      <div className="section-intro">
        <span className="eyebrow">BUG INTAKE</span><h2>Tell us what went wrong</h2>
        <p>Share the details you have. The analysis agents will help organize the report.</p>
      </div>
      <form className="bug-form" onSubmit={handleSubmit}>
        <div className="form-section">
          <div className="form-section-heading"><span className="form-step">01</span><div><h3>Issue details</h3><p>Identify the affected project and area.</p></div></div>
          <div className="form-grid">
            <label className="field-label">Bug title <span className="required">*</span><input name="title" value={form.title} onChange={handleInputChange} placeholder="e.g. Login fails after password reset" required minLength={3} /><small>A short summary of the issue</small></label>
            <label className="field-label">Programming language<input name="language" value={form.language} onChange={handleInputChange} placeholder="e.g. Python" /><small>Language or runtime, if known</small></label>
            <label className="field-label">Project or product<input name="project_name" value={form.project_name} onChange={handleInputChange} placeholder="e.g. Core Service" /></label>
            <label className="field-label">Component<input name="component" value={form.component} onChange={handleInputChange} placeholder="e.g. Authentication" /><small>The module or feature affected</small></label>
            <label className="field-label">Reported severity<select name="severity" value={form.severity} onChange={handleInputChange}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label>
            <label className="field-label">Reported priority<select name="priority" value={form.priority} onChange={handleInputChange}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>
            <label className="field-label field-full">Description <span className="required">*</span><textarea className="description-input" name="description" value={form.description} onChange={handleInputChange} rows="5" minLength={10} placeholder="What did you expect to happen? What happened instead? Include the steps to reproduce if you can." required /><small>Include what you were doing and what you observed.</small></label>
          </div>
        </div>

        <div className="form-section technical-section">
          <div className="form-section-heading"><span className="form-step">02</span><div><h3>Technical context</h3><p>Logs and traces help pinpoint where a failure occurred.</p></div></div>
          <div className="form-grid">
            <label className="field-label field-full">Error logs<textarea className="code-input" name="error_logs" value={form.error_logs} onChange={handleInputChange} rows="5" placeholder="Paste relevant application logs or error messages..." spellCheck="false" /><small>Paste the relevant error output, if available.</small></label>
            <label className="field-label field-full">Stack trace<textarea className="code-input" name="stack_trace" value={form.stack_trace} onChange={handleInputChange} rows="5" placeholder={'Traceback (most recent call last):\\n  File "app.py", line 42, in handler...'} spellCheck="false" /><small>Include the complete stack trace where possible.</small></label>
          </div>
          <label className="file-drop">
            <input type="file" accept=".txt,.log,.json,.csv,.md" onChange={handleFileUpload} />
            <span className="upload-icon"><Icon name="upload" size={21} /></span>
            <span className="file-drop-copy"><strong>Attach a log or report file</strong><small>Choose a TXT, LOG, JSON, CSV or MD file (max 2 MB)</small></span>
            <span className="button button-outline">Browse files</span>
          </label>
        </div>
        <div className="form-actions"><span><span className="required">*</span> Required fields</span><button type="submit" className="button button-primary" disabled={loading}>{loading ? <><span className="spinner" /> Submitting…</> : <>Submit bug report <Icon name="arrow" size={17} /></>}</button></div>
      </form>
    </section>
  )

  const renderHistory = () => (
    <section className="content-card page-content">
      <div className="section-intro section-intro-row">
        <div><span className="eyebrow">ISSUE TRACKING</span><h2>Submitted bug reports</h2><p>Review incoming issues and their automated analysis.</p></div>
        <button type="button" className="button button-primary" onClick={() => navigate('submit')}><Icon name="plus" size={17} /> New report</button>
      </div>
      <div className="filter-toolbar">
        <label className="search-field"><Icon name="search" size={18} /><input aria-label="Search bugs" placeholder="Search by title or bug ID" value={historyFilter.text} onChange={(event) => setHistoryFilter((previous) => ({ ...previous, text: event.target.value }))} /></label>
        <select aria-label="Filter by severity" value={historyFilter.severity} onChange={(event) => setHistoryFilter((previous) => ({ ...previous, severity: event.target.value }))}><option value="">All severities</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select>
        <select aria-label="Filter by status" value={historyFilter.status} onChange={(event) => setHistoryFilter((previous) => ({ ...previous, status: event.target.value }))}><option value="">All statuses</option><option value="new">New</option><option value="in_progress">In progress</option><option value="resolved">Resolved</option><option value="closed">Closed</option></select>
        <span className="result-count">{filteredBugs.length} {filteredBugs.length === 1 ? 'report' : 'reports'}</span>
      </div>
      <div className="bug-list">
        {filteredBugs.length === 0 ? (
          <div className="empty-state"><span className="empty-icon"><Icon name="inbox" size={24} /></span><strong>No bug reports match</strong><p>Try adjusting your filters or submit a new report.</p></div>
        ) : filteredBugs.map((bug) => (
          <article key={bug.bug_id} className="bug-card">
            <div className="bug-card-header">
              <div className="bug-heading"><span className="bug-id">{bug.bug_id}</span><h3>{bug.title}</h3></div>
              <span className={`severity-badge severity-${bug.severity || 'unknown'}`}>{bug.severity || 'Unknown'}</span>
            </div>
            <p className="bug-description">{bug.description}</p>
            <div className="bug-meta">
              <span><Icon name="layers" size={15} />{bug.project_name || 'Project not specified'}</span>
              <span><Icon name="grid" size={15} />{bug.component || 'Unassigned'}</span>
              <span className={`status-badge status-${(bug.status || 'new').toLowerCase()}`}><i />{(bug.status || 'new').replaceAll('_', ' ')}</span>
              <span><Icon name="clock" size={15} />{formatDate(bug.created_at)}</span>
            </div>
            {renderAnalysis(bug)}
          </article>
        ))}
      </div>
    </section>
  )

  const renderKnowledge = () => (
    <section className="content-card page-content">
      <div className="section-intro"><span className="eyebrow">HISTORICAL KNOWLEDGE</span><h2>Build your defect library</h2><p>Import historical reports to power semantic search with relevant past issues.</p></div>
      <div className="knowledge-layout">
        <div className="knowledge-main">
          <label className="dataset-drop">
            <input type="file" accept=".csv,.json" onChange={(event) => setUploadedDataset(event.target.files?.[0] || null)} />
            <span className="dataset-icon"><Icon name="upload" size={24} /></span>
            <strong>{uploadedDataset ? uploadedDataset.name : 'Choose a dataset to import'}</strong>
            <span>{uploadedDataset ? `${(uploadedDataset.size / 1024).toFixed(1)} KB · Ready to import` : 'Select a CSV or JSON file from your device'}</span>
            <span className="button button-outline">{uploadedDataset ? 'Change file' : 'Browse files'}</span>
            <small>Supported formats: .CSV and .JSON</small>
          </label>
          <div className="import-actions"><button type="button" className="button button-primary" onClick={handleDatasetImport} disabled={loading || !uploadedDataset}>{loading ? <><span className="spinner" /> Importing…</> : <>Import dataset <Icon name="arrow" size={17} /></>}</button><span>Records are added to your local vector collection.</span></div>
        </div>
        <aside className="knowledge-aside">
          <div className="aside-heading"><span className="stat-icon violet"><Icon name="database" /></span><div><strong>Knowledge base</strong><small>Local vector collection</small></div></div>
          <div className="knowledge-metric"><span>Indexed records</span><strong>{stats.record_count || 0}</strong></div>
          <div className="collection-detail"><span>Collection</span><code>{stats.collection_name || 'historical_bug_reports'}</code></div>
          <div className="storage-note"><span className="live-dot" /> Stored locally with ChromaDB</div>
        </aside>
      </div>
      <div className="info-callout"><Icon name="file" size={18} /><span><strong>Prepare your dataset</strong> Include a summary and description for best search results. Optional fields such as component, resolution, logs and severity add useful context.</span></div>
    </section>
  )

  const renderSearch = () => (
    <section className="content-card page-content search-page">
      <div className="search-hero">
        <div className="search-orb"><Icon name="sparkles" size={25} /></div>
        <span className="eyebrow">SIMILARITY RETRIEVAL</span>
        <h2>Find the signal in past issues</h2>
        <p>Describe the issue and surface related defects from your indexed history.</p>
      </div>
      <form onSubmit={handleSemanticSearch} className="semantic-search-form">
        <label htmlFor="semantic-query">Describe the bug or symptoms</label>
        <textarea id="semantic-query" rows="5" value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} placeholder="Describe the issue, error message, or behavior you are investigating…" required />
        <div className="search-form-footer"><span><Icon name="database" size={15} /> Searching {stats.record_count || 0} indexed historical records</span><button type="submit" className="button button-primary" disabled={loading || !searchQuery.trim()}>{loading ? <><span className="spinner" /> Searching…</> : <><Icon name="search" size={17} /> Run search</>}</button></div>
      </form>
      {hasSearched && (
        <div className="search-results">
          <div className="results-heading"><div><span className="eyebrow">SEARCH RESULTS</span><h3>Related historical issues</h3></div><span className="result-count">{searchResults.length} matches</span></div>
          {searchResults.length ? searchResults.map((result) => {
            const rawScore = Number(result.similarity_score)
            const percent = Number.isFinite(rawScore) ? Math.max(0, Math.min(100, Math.round(rawScore <= 1 ? rawScore * 100 : rawScore))) : null
            return (
              <article key={result.bug_id} className="result-card">
                <div className="result-topline"><span className="bug-id">{result.bug_id}</span>{percent !== null && <span className="match-score"><span>{percent}%</span> similar</span>}</div>
                <h3>{result.title}</h3><p>{result.description}</p>
                <div className="result-meta"><span><strong>Resolution</strong>{result.resolution}</span></div>
              </article>
            )
          }) : <div className="empty-state"><span className="empty-icon"><Icon name="search" size={23} /></span><strong>No similar issues found</strong><p>Try adding more symptoms or details to your query.</p></div>}
        </div>
      )}
      {!hasSearched && !stats.record_count && <div className="empty-state search-empty"><span className="empty-icon"><Icon name="database" size={22} /></span><strong>Your search starts with a knowledge base</strong><p>Import a CSV or JSON dataset to find similar historical bugs.</p><button type="button" className="text-button" onClick={() => navigate('knowledge')}>Go to Knowledge Base <Icon name="arrow" size={15} /></button></div>}
    </section>
  )

  const renderSystem = () => (
    <section className="content-card page-content">
      <div className="section-intro"><span className="eyebrow">PLATFORM DETAILS</span><h2>System overview</h2><p>A quick look at the services and technology powering your workspace.</p></div>
      <div className="system-grid">
        <article className="system-card"><span className="system-icon blue"><Icon name="bug" size={21} /></span><div><span>Project</span><strong>{systemInfo.project || 'Intelligent Bug Diagnosis Platform'}</strong></div></article>
        <article className="system-card"><span className="system-icon green"><Icon name="database" size={21} /></span><div><span>Database</span><strong>{systemInfo.database || 'SQLite'}</strong></div></article>
        <article className="system-card"><span className="system-icon violet"><Icon name="layers" size={21} /></span><div><span>Vector store</span><strong>{systemInfo.vector_store || 'ChromaDB'}</strong></div></article>
        {systemInfo.embedding_model && <article className="system-card"><span className="system-icon amber"><Icon name="sparkles" size={21} /></span><div><span>Embedding model</span><strong>{systemInfo.embedding_model}</strong></div></article>}
      </div>
      <div className="system-status"><span className="live-dot" /><span><strong>Local-first setup</strong><small>Bug reports and vector data are managed by your local services.</small></span><span className="system-status-tag">Ready</span></div>
    </section>
  )

  const renderPage = () => {
    switch (activePage) {
      case 'submit': return renderSubmit()
      case 'history': return renderHistory()
      case 'knowledge': return renderKnowledge()
      case 'search': return renderSearch()
      case 'system': return renderSystem()
      default: return renderDashboard()
    }
  }

  return (
    <div className="app-shell">
      {mobileNavOpen && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setMobileNavOpen(false)} />}
      <aside className={`sidebar ${mobileNavOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-block">
          <div className="brand-mark"><Icon name="bug" size={24} /></div>
          <div className="brand-copy"><strong>Bug Diagnosis</strong><small>INTELLIGENT PLATFORM</small></div>
          <button className="mobile-close" type="button" aria-label="Close navigation" onClick={() => setMobileNavOpen(false)}><Icon name="close" /></button>
        </div>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="nav-menu" aria-label="Main navigation">
          {navItems.map((item) => (
            <button key={item.id} type="button" className={`nav-button ${activePage === item.id ? 'active' : ''}`} aria-current={activePage === item.id ? 'page' : undefined} onClick={() => navigate(item.id)}>
              <Icon name={item.icon} size={19} /><span>{item.label}</span>{item.id === 'history' && bugs.length > 0 && <small className="nav-count">{bugs.length}</small>}
            </button>
          ))}
        </nav>
        <div className="sidebar-spacer" />
        <div className="sidebar-health"><span className="health-icon"><Icon name="activity" size={17} /></span><div><strong>Services are local</strong><small>SQLite · ChromaDB</small></div><span className="health-dot" /></div>
        <div className="sidebar-footer">Intelligent Bug Diagnosis <span>Local workspace</span></div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <div className="topbar-left">
            <button type="button" className="menu-toggle" aria-label="Open navigation" aria-expanded={mobileNavOpen} onClick={() => setMobileNavOpen(true)}><Icon name="menu" /></button>
            <div><div className="breadcrumb"><span>Workspace</span><span>/</span><strong>{pageTitles[activePage]}</strong></div><h1>{pageTitles[activePage]}</h1></div>
          </div>
          <div className="topbar-actions"><span className="connection-indicator"><i /> Local environment</span><button type="button" className="button button-primary topbar-cta" onClick={() => navigate('submit')}><Icon name="plus" size={17} /><span>New bug report</span></button></div>
        </header>
        {notification && <div className={`notification notification-${notification.type}`} role="status"><span className="notification-icon"><Icon name={notification.type === 'error' ? 'alert' : 'check'} size={17} /></span><span>{notification.message}</span><button type="button" aria-label="Dismiss notification" onClick={() => setNotification(null)}><Icon name="close" size={16} /></button></div>}
        <div className={`page-view ${activePage === 'dashboard' ? 'dashboard-view' : ''}`}>{renderPage()}</div>
        <footer className="app-footer"><span>Intelligent Bug Diagnosis <i /> Workspace</span><span>Local-first issue intelligence</span></footer>
      </main>
    </div>
  )
}

export default App
