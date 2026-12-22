import React, { useCallback, useEffect, useMemo, useState } from 'react'
import './App.css'
import Sidebar from './components/Sidebar'
import './components/SystemLayout.css'
import SystemInfoPage from './components/SystemInfoPage'
import ArchitecturePage from './components/ArchitecturePage'
import EvaluationPage from './components/EvaluationPage'
import SemanticSearch, { SearchTitle } from './components/SemanticSearch'
import { ApprovalRules, GrowthHeader, GrowthMetrics, GrowthQueue } from './components/KnowledgeGrowth'
import KnowledgeBase from './components/KnowledgeBase'
import './components/Dashboard.css'
import { CouncilHeader, CouncilSource } from './components/Council'
import Analytics, { analyticsQuery, defaultFilters } from './components/Analytics'
import CodeFixForm from './components/CodeFixForm'
import SubmitBug from './components/SubmitBug'
import BugDiagnosis from './components/BugDiagnosis'
import BugHistory, { reportFields } from './components/BugHistory'
import { AuthScreen } from './components/AuthViews'
import { AccountSettingsPage, SystemTitle } from './components/SystemPages'
import { Callout, DiffViewer, EmptyState, Icon, Modal, Pagination, StatCard } from './components/ui'

const kbPageSize = 15
const defaultHistoryFilter = { text: '', severity: '', status: '', priority: '', sort: 'newest' }
const newestFirst = (a, b) => (b.created_at || '').localeCompare(a.created_at || '')
const panelStyles = { 'bug-detail': 'diagnosis-page', analytics: 'da-page', dashboard: 'overview', knowledge: 'kb-page', growth: 'growth-page', search: 'semantic-page', evaluation: 'evaluation-page', architecture: 'system-layout architecture-page', system: 'system-layout system-info-page', auth: 'system-layout account-page' }

const unavailable = 'Cannot reach the API. Check that FastAPI is running on port 8000 and the Vite proxy is configured.'

async function request(path, options = {}) {
  try {
    return await fetch(path, { ...options, credentials: 'same-origin' })
  } catch {
    throw new Error(unavailable)
  }
}

async function authRequest(action, body) {
  const response = await request('/api/auth/' + action, body === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (action === 'me' && response.status === 401) return null
  return readApiResult(response)
}

async function readApiResult(response) {
  const result = await response.json().catch(() => null)
  if (!result) throw new Error(response.status >= 500 ? unavailable : 'Unexpected API response. Check the /api proxy.')
  if (!response.ok) {
    const detail = result.detail
    if (Array.isArray(detail)) {
      throw new Error(detail.map(e => e.loc.slice(1).join('.') + ': ' + e.msg).join(' '))
    }
    throw new Error(typeof detail === 'string' ? detail : 'Request failed (HTTP ' + response.status + ').')
  }
  return result
}

function resetTokenFromUrl() {
  return new URLSearchParams(window.location.hash.slice(1)).get('reset_token')
    || new URLSearchParams(window.location.search).get('reset_token') || ''
}

const emptyFix = {
  title: '',
  language: 'Python',
  description: '',
  original_code: '',
  error_message: '',
  stack_trace: '',
  affected_file: '',
  line_number: '',
  expected_behavior: '',
}

const defaultForm = {
  title: '',
  description: '',
  expected_behavior: '',
  actual_behavior: '',
  steps_to_reproduce: '',
  environment: '',
  language: 'Python',
  project_name: 'Core Service',
  component: 'API',
  severity: 'medium',
  priority: 'medium',
  source_code: '',
  error_logs: '',
  stack_trace: '',
}

const pageTitles = {
  dashboard: 'Overview Dashboard',
  submit: 'Submit Bug',
  history: 'Bug History',
  'bug-detail': 'Bug Diagnosis Details',
  codefix: 'Code Fix & Diff',
  council: 'Multi-LLM Council & Evaluation Arena',
  analytics: 'Defect Pattern Analytics',
  knowledge: 'Historical Knowledge Base',
  growth: 'Knowledge Base Growth',
  search: 'Semantic Search',
  evaluation: 'Evaluation & Testing',
  architecture: 'System Architecture',
  system: 'System Information',
  auth: 'Settings & Account',
}

function formatDate(value, locale) {
  if (!value) return 'Recently'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? 'Recently'
    : date.toLocaleDateString(locale, { month: 'short', day: 'numeric', year: 'numeric' })
}

function App() {
  const [authUser, setAuthUser] = useState(null)
  const signedIn = Boolean(authUser)
  const [initialResetToken] = useState(resetTokenFromUrl)
  const [authMode, setAuthMode] = useState(initialResetToken ? 'reset' : 'login')
  const [restoring, setRestoring] = useState(!initialResetToken)

  const [activePage, setActivePage] = useState('dashboard')
  const [selectedBugId, setSelectedBugId] = useState('')
  const [bugs, setBugs] = useState([])
  const [draft, setDraft] = useState(null)
  const preferences = authUser?.preferences
  const form = draft ?? {
    ...defaultForm,
    language: preferences?.use_default_language === false ? defaultForm.language : preferences?.default_language || defaultForm.language,
  }
  const [loading, setLoading] = useState(false)
  const [stats, setStats] = useState({ record_count: 0, chunk_count: 0 })
  const [searchQuery, setSearchQuery] = useState('Application crashes after many retries in the database pool.')
  const [searchResults, setSearchResults] = useState([])
  const [hasSearched, setHasSearched] = useState(false)
  const [systemInfo, setSystemInfo] = useState(null)
  const [refreshingSystem, setRefreshingSystem] = useState(true)
  const [evaluationSummary, setEvaluationSummary] = useState(null)
  const [refreshingMetrics, setRefreshingMetrics] = useState(false)
  const [notification, setNotification] = useState(null)

  const [historyFilter, setHistoryFilter] = useState(defaultHistoryFilter)
  const [historyPage, setHistoryPage] = useState(1)
  const [deleteTargetBug, setDeleteTargetBug] = useState(null)

  const [kbRecords, setKbRecords] = useState({ total: 0, records: [] })
  const [kbFilter, setKbFilter] = useState({ q: '', component: '', source: '' })
  const [kbPage, setKbPage] = useState(1)
  const [selectedKbRecord, setSelectedKbRecord] = useState(null)
  const [uploadedDataset, setUploadedDataset] = useState(null)

  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [codeFixTab, setCodeFixTab] = useState('preset')
  const [presets, setPresets] = useState([])
  const [selectedPreset, setSelectedPreset] = useState('')
  const [fixDrafts, setFixDrafts] = useState({})
  const codeFixForm = fixDrafts[codeFixTab] || emptyFix
  const [proposal, setProposal] = useState(null)
  const setCodeFixForm = update => setFixDrafts(previous => ({
    ...previous, [codeFixTab]: update(previous[codeFixTab] || emptyFix),
  }))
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
  const [evaluationHistory, setEvaluationHistory] = useState([])
  const [providerConfig, setProviderConfig] = useState({
    provider: 'ollama',
    api_key: '',
    base_url: 'http://127.0.0.1:11434',
    model: 'qwen2.5-coder:7b',
    enabled: true,
  })
  const [codeFixProvider, setCodeFixProvider] = useState('')
  const codeFixResult = proposal?.form === codeFixForm && proposal.mode === codeFixTab
    && proposal.provider === codeFixProvider ? proposal.result : null

  const [analytics, setAnalytics] = useState(null)
  const [analyticsFilters, setAnalyticsFilters] = useState(defaultFilters)

  const [growthBugs, setGrowthBugs] = useState([])
  const [growthSelected, setGrowthSelected] = useState('')
  const [growthResolution, setGrowthResolution] = useState('')
  const [growthFix, setGrowthFix] = useState('')
  const [growthRootCause, setGrowthRootCause] = useState('')

  const showNotification = useCallback((message, type = 'success') => {
    setNotification({ message, type })
  }, [])

  useEffect(() => {
    if (!notification) return
    const timer = window.setTimeout(() => setNotification(null), 4000)
    return () => window.clearTimeout(timer)
  }, [notification])

  useEffect(() => {
    for (const storage of [localStorage, sessionStorage]) {
      storage.removeItem('bugsense_auth_token')
      storage.removeItem('bugsense_auth_user')
    }
    if (initialResetToken) {
      window.history.replaceState(null, '', window.location.pathname)
      return
    }
    let active = true
    authRequest('me')
      .then(result => { if (active) setAuthUser(result?.user || null) })
      .catch(error => { if (active) showNotification(error.message, 'error') })
      .finally(() => { if (active) setRestoring(false) })
    return () => { active = false }
  }, [initialResetToken, showNotification])

  const apiFetch = useCallback(async (path, options = {}) => {
    const response = await request(path, options)
    if (response.status === 401 && signedIn && !path.startsWith('/api/auth/')) {
      setAuthUser(null)
      setDraft(null)
      showNotification('Session expired. Please sign in again.', 'error')
    }
    return response
  }, [signedIn, showNotification])

  const loadBugs = useCallback(async () => {
    if (!signedIn) return
    const response = await apiFetch('/api/bugs')
    if (response.ok) {
      const latest = await response.json()
      setBugs(latest)
      setSubmittedForFix(latest)
    }
  }, [apiFetch, signedIn])

  const loadKnowledgeStats = useCallback(async () => {
    if (!signedIn) return
    const response = await apiFetch('/api/knowledge-base/stats')
    if (response.ok) setStats(await response.json())
  }, [apiFetch, signedIn])

  const loadKbRecords = useCallback(async (override = null, pageOverride = null) => {
    if (!signedIn) return
    const f = override || kbFilter
    const pageNum = pageOverride || kbPage
    const params = new URLSearchParams({ limit: String(kbPageSize), offset: String((pageNum - 1) * kbPageSize) })
    if (f.q) params.set('q', f.q)
    if (f.component) params.set('component', f.component)
    if (f.source) params.set('source', f.source)
    const response = await apiFetch(`/api/knowledge-base/records?${params.toString()}`)
    if (response.ok) setKbRecords(await response.json())
  }, [apiFetch, signedIn, kbFilter, kbPage])

  const loadEvaluationSummary = async () => {
    if (!signedIn || refreshingMetrics) return
    setRefreshingMetrics(true)
    try {
      const response = await apiFetch('/api/evaluation/summary')
      if (response.status !== 401) setEvaluationSummary(await readApiResult(response))
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setRefreshingMetrics(false)
    }
  }

  const loadSystemInfo = useCallback(async () => {
    if (!signedIn) return
    const response = await apiFetch('/api/system-info')
    if (response.ok) setSystemInfo(await response.json())
    return response.ok
  }, [apiFetch, signedIn])

  const refreshSystemInfo = async () => {
    if (refreshingSystem) return
    setRefreshingSystem(true)
    try {
      if (!await loadSystemInfo()) showNotification('Could not refresh system information. Try again.', 'error')
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setRefreshingSystem(false)
    }
  }

  const loadAnalytics = useCallback(async (overrideFilters = null) => {
    if (!signedIn) return
    setLoading(true)
    try {
      const filtersToUse = overrideFilters || analyticsFilters
      const params = analyticsQuery(filtersToUse)
      const response = await apiFetch(`/api/analytics/defects?${params.toString()}`)
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to load analytics.')
      setAnalytics(result)
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }, [analyticsFilters, apiFetch, signedIn, showNotification])

  const loadGrowthBugs = useCallback(async () => {
    if (!signedIn || authUser?.role !== 'admin') return
    const response = await apiFetch('/api/knowledge-growth')
    if (response.ok) setGrowthBugs(await response.json())
  }, [apiFetch, signedIn, authUser?.role])

  const loadEvaluationHistory = useCallback(async () => {
    if (!signedIn || authUser?.role !== 'admin') return
    const response = await apiFetch('/api/llm/evaluations')
    if (response.ok) setEvaluationHistory(await response.json())
  }, [apiFetch, signedIn, authUser?.role])

  useEffect(() => {
    let active = true
    if (!signedIn) return () => { active = false }
    const loadWorkspace = async () => {
      setRefreshingSystem(true)
      const [
        bugsResponse,
        statsResponse,
        systemResponse,
        presetsResponse,
        submittedFixResponse,
        providersResponse,
        analyticsResponse,
        kbRecordsResponse,
        evalSummaryResponse,
      ] = await Promise.all([
        apiFetch('/api/bugs'),
        apiFetch('/api/knowledge-base/stats'),
        apiFetch('/api/system-info'),
        apiFetch('/api/code-fix/presets'),
        apiFetch('/api/code-fix/submitted-bugs'),
        apiFetch('/api/llm/providers'),
        apiFetch('/api/analytics/defects'),
        apiFetch(`/api/knowledge-base/records?limit=${kbPageSize}&offset=0`),
        apiFetch('/api/evaluation/summary'),
      ])
      if (!active) return
      if (bugsResponse.ok) setBugs(await bugsResponse.json())
      if (statsResponse.ok) setStats(await statsResponse.json())
      if (systemResponse.ok) setSystemInfo(await systemResponse.json())
      if (presetsResponse.ok) setPresets((await presetsResponse.json()).presets || [])
      if (submittedFixResponse.ok) setSubmittedForFix(await submittedFixResponse.json())
      if (providersResponse.ok) {
        const current = (await providersResponse.json()).providers || {}
        setProviders(current)
        if (current.ollama?.configured) {
          setProviderConfig(previous => previous.provider === 'ollama' ? {
            ...previous, model: current.ollama.model, base_url: current.ollama.base_url ?? previous.base_url, enabled: current.ollama.enabled,
          } : previous)
        }
      }
      if (analyticsResponse.ok) setAnalytics(await analyticsResponse.json())
      if (kbRecordsResponse.ok) setKbRecords(await kbRecordsResponse.json())
      if (evalSummaryResponse.ok) setEvaluationSummary(await evalSummaryResponse.json())
    }
    loadWorkspace()
      .catch(error => { if (active) showNotification(error.message, 'error') })
      .finally(() => { if (active) setRefreshingSystem(false) })
    return () => { active = false }
  }, [apiFetch, signedIn, showNotification])

  useEffect(() => {
    let active = true
    if (!signedIn || authUser?.role !== 'admin') return () => { active = false }
    const loadAdminData = async () => {
      const [evalResponse, growthResponse] = await Promise.all([
        apiFetch('/api/llm/evaluations'),
        apiFetch('/api/knowledge-growth'),
      ])
      if (!active) return
      if (evalResponse.ok) setEvaluationHistory(await evalResponse.json())
      if (growthResponse.ok) setGrowthBugs(await growthResponse.json())
    }
    loadAdminData().catch(error => { if (active) showNotification(error.message, 'error') })
    return () => { active = false }
  }, [apiFetch, signedIn, authUser?.role, showNotification])

  const filteredBugs = useMemo(() => {
    const list = bugs.filter((bug) => {
      const query = historyFilter.text.trim().toLowerCase()
      const fields = reportFields(bug)
      return [bug.title, bug.bug_id, fields.component].some(value => value?.toLowerCase().includes(query))
        && ['severity', 'priority', 'status'].every(key => !historyFilter[key] || fields[key] === historyFilter[key])
    })
    const severityRank = { critical: 4, high: 3, medium: 2, low: 1 }
    if (historyFilter.sort === 'oldest') {
      return [...list].sort((a, b) => (a.created_at || '').localeCompare(b.created_at || ''))
    }
    if (historyFilter.sort === 'severity') {
      return [...list].sort((a, b) => (severityRank[reportFields(b).severity] || 0) - (severityRank[reportFields(a).severity] || 0))
    }
    return list.sort(newestFirst)
  }, [bugs, historyFilter])

  const pageSize = 8
  const historyTotalPages = Math.max(1, Math.ceil(filteredBugs.length / pageSize))
  const currentPage = Math.min(historyPage, historyTotalPages)
  const paginatedBugs = filteredBugs.slice((currentPage - 1) * pageSize, currentPage * pageSize)

  const severityCounts = useMemo(() => bugs.reduce((counts, bug) => {
    const severity = (bug.severity || 'unknown').toLowerCase()
    counts[severity] = (counts[severity] || 0) + 1
    return counts
  }, {}), [bugs])

  const navigate = (page, bugId = null) => {
    if (page === 'history' && bugId) {
      const matchesId = bug => bug.bug_id === bugId
      let index = filteredBugs.findIndex(matchesId)
      if (index === -1) {
        // A previous history filter can hide the dashboard selection.
        setHistoryFilter(defaultHistoryFilter)
        index = [...bugs].sort(newestFirst).findIndex(matchesId)
      }
      setHistoryPage(index < 0 ? 1 : Math.floor(index / pageSize) + 1)
    }
    if (bugId || page === 'history') setSelectedBugId(bugId || '')
    setActivePage(page)
    setMobileNavOpen(false)
  }

  // --- Auth Actions ---
  const handleLogin = async (payload) => {
    setLoading(true)
    try {
      const result = await authRequest('login', payload)
      setAuthUser(result.user)
      setActivePage('dashboard')
      showNotification(`Welcome back, ${result.user.full_name || result.user.username}.`)
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleRegister = async (payload) => {
    setLoading(true)
    try {
      const body = {
        full_name: payload.full_name.trim(),
        email: payload.email.trim(),
        password: payload.password,
        confirm_password: payload.confirm_password,
        ...(payload.username.trim() ? { username: payload.username.trim() } : {}),
      }
      const result = await authRequest('register', body)
      setAuthUser(result.user)
      setActivePage('dashboard')
      showNotification('Account created and signed in.')
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleForgotPassword = async (email) => {
    setLoading(true)
    try {
      const result = await authRequest('forgot-password', { email })
      return result
    } catch (error) {
      showNotification(error.message, 'error')
      return null
    } finally {
      setLoading(false)
    }
  }

  const handleResetPassword = async (payload) => {
    setLoading(true)
    try {
      const result = await authRequest('reset-password', payload)
      showNotification(result.message)
      return true
    } catch (error) {
      showNotification(error.message, 'error')
      return false
    } finally {
      setLoading(false)
    }
  }

  const handleUpdatePreferences = async (payload) => {
    setLoading(true)
    try {
      const response = await apiFetch('/api/auth/preferences', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      const result = await readApiResult(response)
      setAuthUser(result.user)
      showNotification('Profile and preferences saved.')
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const handleChangePassword = async (payload) => {
    setLoading(true)
    try {
      const response = await apiFetch('/api/auth/change-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      await readApiResult(response)
      showNotification('Password updated successfully.')
      return true
    } catch (error) {
      showNotification(error.message, 'error')
      return false
    } finally {
      setLoading(false)
    }
  }

  const logout = async () => {
    try {
      await authRequest('logout', {})
    } catch (error) {
      showNotification('Sign out failed. ' + error.message, 'error')
      return
    }
    setAuthUser(null)
    setDraft(null)
    setSystemInfo(null)
    setBugs([])
    setSubmittedForFix([])
    setFixDrafts({})
    setSelectedPreset('')
    setSubmittedBugId('')
    setProposal(null)
    setAnalytics(null)
    setEvaluationHistory([])
    setGrowthBugs([])
    setGrowthSelected('')
    setGrowthResolution('')
    setGrowthFix('')
    setGrowthRootCause('')
    setSelectedBugId('')
    setAuthMode('login')
    showNotification('Signed out securely.')
  }

  // --- Bug Operations ---
  const handleInputChange = (event) => {
    const { name, value } = event.target
    setDraft({ ...form, [name]: value })
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setLoading(true)
    try {
      const response = await apiFetch('/api/bugs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Unable to submit bug report.')
      setDraft(null)
      await Promise.all([loadBugs(), loadAnalytics()])
      setSelectedBugId(data.bug_id)
      showNotification(`Bug ${data.bug_id} submitted and diagnosed.`)
      setActivePage('bug-detail')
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
      const response = await apiFetch('/api/bugs/upload', { method: 'POST', body: data })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to upload file.')
      await Promise.all([loadBugs(), loadAnalytics()])
      setSelectedBugId(result.bug_id)
      showNotification(`Uploaded file created and diagnosed ${result.bug_id}.`)
      setActivePage('bug-detail')
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const retryBugAnalysis = async (bugId) => {
    setLoading(true)
    try {
      const response = await apiFetch(`/api/bugs/${bugId}/analysis/retry`, { method: 'POST' })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to retry analysis.')
      await loadBugs()
      showNotification(`Re-ran diagnosis pipeline for ${bugId}.`)
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const confirmDeleteBug = async () => {
    if (!deleteTargetBug) return
    setLoading(true)
    try {
      const response = await apiFetch(`/api/bugs/${deleteTargetBug.bug_id}`, { method: 'DELETE' })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to delete bug report.')
      if (selectedBugId === deleteTargetBug.bug_id) {
        setSelectedBugId('')
        if (activePage === 'bug-detail') setActivePage('history')
      }
      setDeleteTargetBug(null)
      await Promise.all([loadBugs(), loadAnalytics()])
      showNotification(`Deleted ${deleteTargetBug.bug_id}.`)
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  // --- Knowledge Base & Growth ---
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
      const response = await apiFetch('/api/knowledge-base/import', { method: 'POST', body: formData })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to import dataset.')
      await Promise.all([loadKnowledgeStats(), loadKbRecords()])
      setUploadedDataset(null)
      showNotification(`Imported ${result.imported_records} records (${result.indexed_chunks || 0} chunks).`)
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
      const response = await apiFetch('/api/knowledge-base/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: searchQuery, limit: 6 }),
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

  const resolveGrowthBug = async () => {
    if (!growthSelected) {
      showNotification('Select a submitted bug.', 'error')
      return
    }
    if (growthResolution.trim().length < 10) {
      showNotification('Enter a confirmed resolution of at least 10 characters.', 'error')
      return
    }
    setLoading(true)
    try {
      const response = await apiFetch(`/api/bugs/${growthSelected}/resolve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          confirmed_resolution: growthResolution,
          confirmed_fix_details: growthFix,
          confirmed_root_cause: growthRootCause || null,
          resolution_status: 'resolved',
        }),
      })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to save resolution.')
      showNotification(`Resolution saved for ${result.bug_id}.`)
      await Promise.all([loadGrowthBugs(), loadKnowledgeStats(), loadBugs()])
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const approveGrowthBug = async () => {
    if (!growthSelected) {
      showNotification('Select a submitted bug.', 'error')
      return
    }
    setLoading(true)
    try {
      const response = await apiFetch(`/api/bugs/${growthSelected}/knowledge-approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          confirmed_resolution: growthResolution,
          confirmed_fix_details: growthFix,
          confirmed_root_cause: growthRootCause || null,
        }),
      })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to approve record.')
      if (result.kb_indexed) showNotification(`${result.bug_id} was approved and indexed.`)
      else showNotification(result.kb_indexing_error || 'Record approved, but indexing failed.', 'error')
      await Promise.all([loadGrowthBugs(), loadKnowledgeStats(), loadBugs(), loadKbRecords()])
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  // --- Code Fix & Council ---
  const selectPreset = (presetId) => {
    setSelectedPreset(presetId)
    const preset = presets.find((item) => item.id === presetId)
    setFixDrafts(previous => ({
      ...previous,
      preset: preset ? {
        ...emptyFix,
        title: preset.title,
        language: preset.language,
        description: preset.description || '',
        original_code: preset.original_code,
        error_message: preset.defect_type,
      } : emptyFix,
    }))
  }

  const selectSubmittedBugForFix = (bugId) => {
    setSubmittedBugId(bugId)
    const bug = (submittedForFix.length ? submittedForFix : bugs).find(item => item.bug_id === bugId)
    const log = bug?.log_analysis
    setFixDrafts(previous => ({
      ...previous,
      submitted: bug ? {
        ...emptyFix,
        title: bug.title,
        language: bug.language || 'Unknown',
        description: bug.description || '',
        original_code: bug.source_code || '',
        error_message: log?.error_message || log?.exception_type || bug.error_logs || '',
        stack_trace: bug.stack_trace || '',
        affected_file: log?.failure_point?.file_name || '',
        line_number: log?.failure_point?.line_number || '',
        expected_behavior: bug.expected_behavior || '',
      } : emptyFix,
    }))
  }

  const generateCodeFix = async () => {
    const payload = codeFixForm
    setProposal(null)
    setLoading(true)
    try {
      const response = await apiFetch('/api/code-fix/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...payload,
          line_number: payload.line_number ? Number(payload.line_number) : null,
          input_mode: codeFixTab,
          preset_id: codeFixTab === 'preset' ? selectedPreset || null : null,
          provider: codeFixProvider || null,
        }),
      })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Unable to generate the code fix.')
      setProposal({ form: payload, mode: codeFixTab, provider: codeFixProvider, result })
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const copyFixedCode = async () => {
    if (!codeFixResult?.corrected_code) return
    await navigator.clipboard.writeText(codeFixResult.corrected_code)
    showNotification('Fixed code copied to clipboard.')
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
    window.setTimeout(URL.revokeObjectURL.bind(URL, url), 1000)
  }

  const configureProvider = async () => {
    setLoading(true)
    try {
      const response = await apiFetch('/api/llm/providers/configure', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(providerConfig),
      })
      const result = await readApiResult(response)
      setProviders((previous) => ({ ...previous, [providerConfig.provider]: result.provider }))
      setSelectedProviders(previous => previous.filter(name => name !== providerConfig.provider))
      await loadSystemInfo()
      showNotification(`${providerConfig.provider} configuration saved.`)
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const testProvider = async () => {
    setLoading(true)
    try {
      const response = await apiFetch('/api/llm/providers/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider: providerConfig.provider, timeout_seconds: 90 }),
      })
      const result = await readApiResult(response)
      const name = providerConfig.provider
      const connected = result.status === 'connected'
      const message = result.message || result.detail || (connected ? 'Connection successful.' : 'Provider test returned no connection status.')
      showNotification(message, connected ? 'success' : 'error')
      setProviders(previous => ({
        ...previous, [name]: { ...previous[name], available: connected },
      }))
      await loadSystemInfo()
      if (!connected) setSelectedProviders(previous => previous.filter(item => item !== name))
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const runCouncilEvaluation = async (event) => {
    event.preventDefault()
    if (!selectedProviders.length) {
      showNotification('Select at least one provider.', 'error')
      return
    }
    setLoading(true)
    try {
      const response = await apiFetch('/api/llm/evaluate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...councilForm, providers: selectedProviders, timeout_seconds: 180 }),
      })
      const result = await readApiResult(response)
      if (result.consensus?.status === 'no_successful_responses') {
        throw new Error(result.scorecards?.[0]?.error || 'No provider returned a usable evaluation.')
      }
      setEvaluation(result)
      await loadEvaluationHistory()
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const runCouncilDebate = async () => {
    if (!selectedProviders.length) {
      showNotification('Select at least one provider.', 'error')
      return
    }
    setLoading(true)
    try {
      const response = await apiFetch('/api/llm/debate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...councilForm, providers: selectedProviders, timeout_seconds: 180, rounds: 2 }),
      })
      const result = await readApiResult(response)
      const lastRound = result.rounds?.at(-1)
      if (lastRound?.findings.every(item => item.execution_status !== 'success') || result.final_evaluation?.consensus?.status === 'no_successful_responses') {
        throw new Error(result.final_evaluation?.scorecards?.[0]?.error || lastRound?.findings[0]?.error || 'No provider returned a usable debate response.')
      }
      setEvaluation(result.final_evaluation)
      showNotification(`Debate completed in ${result.bounded_round_limit} round(s).`)
      await loadEvaluationHistory()
    } catch (error) {
      showNotification(error.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  const reopenEvaluation = async (evaluationId) => {
    const response = await apiFetch(`/api/llm/evaluate/${evaluationId}`)
    if (response.ok) setEvaluation(await response.json())
  }

  // --- Pages ---
  const renderDashboard = () => {
    const diagnosedCount = bugs.filter(bug => bug.analysis_status === 'completed' && bug.triage_analysis && bug.log_analysis && bug.root_cause_analysis && bug.duplicate_detection && bug.remediation).length
    const pendingOrPartial = bugs.length - diagnosedCount
    const duplicateCount = bugs.filter((bug) => bug.duplicate_detection?.is_duplicate).length
    const confidences = bugs.map((b) => b.triage_analysis?.confidence_score).filter((v) => typeof v === 'number')
    const avgConfidence = confidences.length ? Math.round((confidences.reduce((s, v) => s + v, 0) / confidences.length) * 100) : null
    const recentBugs = bugs.slice(0, 5)
    const severityOrder = ['critical', 'high', 'medium', 'low']

    return (
      <>
        <section className="welcome-panel">
          <div className="welcome-copy">
            <span className="welcome-kicker"><span className="live-dot" /> BUG OPERATIONS</span>
            <h2>Welcome back, {authUser?.full_name || authUser?.username}.</h2>
            <p>Submit defects, run the five-agent RAG pipeline, and inspect evidence-backed root cause and remediation findings.</p>
            <div className="welcome-actions">
              <button type="button" className="button button-light" onClick={() => navigate('submit')}>
                <Icon name="beetle" size={21} /> Submit bug report <Icon name="arrow" size={16} />
              </button>
              <button type="button" className="button button-outline button-dark-outline" onClick={() => navigate('search')}>
                <Icon name="search" size={21} /> Semantic search
              </button>
            </div>
          </div>
          <div className="welcome-art" aria-hidden="true">
            <svg className="welcome-waves" viewBox="0 0 960 300" preserveAspectRatio="none">
              <defs>
                <linearGradient id="wave-sheen" x1="0" y1="1" x2="0.8" y2="0.5">
                  <stop stopColor="#cac3ff" stopOpacity=".7" />
                  <stop offset=".55" stopColor="#647cff" stopOpacity=".6" />
                  <stop offset="1" stopColor="#6a74fc" stopOpacity="0" />
                </linearGradient>
                <linearGradient id="wave-base">
                  <stop stopColor="#8973ff" />
                  <stop offset=".67" stopColor="#4139dd" />
                  <stop offset="1" stopColor="#465bfc" />
                </linearGradient>
              </defs>
              <path d="M185 302Q410 218 515 228T742 216Q878 216 966 155V310H185Z" fill="url(#wave-base)" opacity=".62" />
              <path d="M0 302C382 70 414 225 693 222L698 252Q429 199 184 302Z" fill="url(#wave-sheen)" />
              <g fill="none" stroke="#fff" strokeWidth="2">
                <path opacity=".18" d="M0 302C382 70 414 225 693 222" />
                <path opacity=".36" d="M620 302C792 283 840 172 965 102" />
              </g>
            </svg>
            <div className="art-tile"><Icon name="beetle" /></div>
          </div>
        </section>

        <div className="stat-grid stat-grid-four">
          <StatCard icon="beetle" tone="blue" caption="SUBMISSIONS" label="Total bug reports" value={bugs.length} foot={`${diagnosedCount} diagnosed · ${pendingOrPartial} pending/partial`} />
          <StatCard icon="database" tone="violet" caption="KNOWLEDGE BASE" label="Historical records" value={stats.record_count || 0} foot={`${stats.chunk_count || 0} indexed chunks`} />
          <StatCard icon="search" tone="amber" caption="DUPLICATES" label="Likely duplicates" value={duplicateCount} foot="Detected by semantic similarity" />
          <StatCard icon="activity" tone="green" caption="CONFIDENCE" label="Avg triage confidence" value={avgConfidence == null ? '—' : `${avgConfidence}%`} foot={avgConfidence == null ? 'Submit bugs to compute' : `Across ${confidences.length} analyzed reports`} />
        </div>

        <div className="dashboard-lower">
          <section className="content-card recent-card">
            <div className="card-heading">
              <span className="overview-icon"><Icon name="layers" size={26} /></span>
              <div><span className="eyebrow">LATEST ACTIVITY</span><h3>Recent submissions</h3></div>
              <button type="button" className="text-button" onClick={() => navigate('history')}>View all <Icon name="arrow" size={15} /></button>
            </div>
            {recentBugs.length ? (
              <div className="recent-list">
                {recentBugs.map((bug) => (
                  <button
                    type="button"
                    className="recent-row" data-severity={(bug.severity || "unknown").toLowerCase()}
                    key={bug.bug_id}
                    onClick={() => navigate('history', bug.bug_id)}
                  >
                    <span className="recent-symbol"><Icon name="beetle" size={20} /></span>
                    <div className="recent-main"><strong>{bug.title}</strong><span>{bug.bug_id} <i /> {bug.component || bug.project_name || 'Unassigned'}</span></div>
                    <div className="recent-end"><span className="severity-badge">{bug.severity || 'Unknown'}</span><small>{formatDate(bug.created_at, 'en-GB')}</small></div>
                  </button>
                ))}
              </div>
            ) : (
              <EmptyState
                compact
                icon="inbox"
                title="No bug reports yet"
                description="Submit your first issue or upload a log file to run the 5-agent diagnosis pipeline."
                action={<button type="button" className="text-button" onClick={() => navigate('submit')}>Submit a bug <Icon name="arrow" size={15} /></button>}
              />
            )}
          </section>

          <section className="content-card severity-card">
            <div className="card-heading">
              <span className="overview-icon"><Icon name="bars" size={25} /></span>
              <div><span className="eyebrow">ISSUE BREAKDOWN</span><h3>By severity</h3></div>
              <span className="small-total">{bugs.length} total</span>
            </div>
            {bugs.length ? (
              <div className="severity-breakdown">
                {severityOrder.map((severity) => {
                  const count = severityCounts[severity] || 0
                  const percent = bugs.length ? (count / bugs.length) * 100 : 0
                  return (
                    <div className="severity-row" key={severity} data-severity={severity}>
                      <div className="severity-row-label"><span className="severity-dot" />{severity}<b>{count}</b></div>
                      <div className="severity-track"><span style={{ width: `${percent}%` }} /></div>
                    </div>
                  )
                })}
              </div>
            ) : <EmptyState compact icon="activity" description="Severity breakdown appears when bug reports are submitted." />}
            <div className="severity-note"><Icon name="activity" size={16} /><span>Based on your submitted bug reports</span></div>
          </section>
        </div>
      </>
    )
  }

  const renderHistory = () => (
    <BugHistory
      bugs={bugs} reports={paginatedBugs} initialReportId={selectedBugId || undefined}
      compact={authUser?.preferences?.compact_view}
      filter={historyFilter} onFilter={(key, value) => {
        setHistoryPage(1)
        setHistoryFilter(previous => ({ ...previous, [key]: value }))
      }}
      navigate={navigate} onDelete={setDeleteTargetBug}
      onEvidence={(id) => {
        const filter = { q: id, component: '', source: '' }
        setKbFilter(filter)
        setKbPage(1)
        loadKbRecords(filter, 1)
        navigate('knowledge')
      }}
    >
      <Pagination page={currentPage} totalPages={historyTotalPages} totalItems={filteredBugs.length} onPageChange={setHistoryPage} />
    </BugHistory>
  )

  const renderBugDetail = () => {
    const bug = bugs.find((item) => item.bug_id === selectedBugId)
    if (!bug) {
      return (
        <section className="content-card page-content">
          <EmptyState icon="bug" title="No bug selected" description="Select a bug from Bug History or submit a new report." action={<button type="button" className="button button-primary" onClick={() => navigate('history')}>Go to Bug History</button>} />
        </section>
      )
    }
    return (
      <BugDiagnosis
        key={bug.bug_id} bug={bug} submitted={formatDate(bug.created_at, 'en-GB')}
        loading={loading} onBack={() => navigate('history', bug.bug_id)}
        onRetry={() => retryBugAnalysis(bug.bug_id)}
        onCodeFix={() => {
          setCodeFixTab('submitted')
          selectSubmittedBugForFix(bug.bug_id)
          navigate('codefix')
        }}
      />
    )
  }

  const renderKnowledge = () => (
    <KnowledgeBase
      stats={stats} file={uploadedDataset} onSelectFile={setUploadedDataset}
      onImport={handleDatasetImport} loading={loading}
      filter={kbFilter} setFilter={setKbFilter} results={kbRecords}
      page={kbPage} pageSize={kbPageSize}
      onPageChange={page => {
        setKbPage(page)
        loadKbRecords(kbFilter, page)
      }}
      onInspect={setSelectedKbRecord}
    />
  )

  const renderSearch = () => (
    <SemanticSearch
      query={searchQuery} setQuery={setSearchQuery} onSearch={handleSemanticSearch}
      count={stats.record_count || 0} loading={loading}
      results={searchResults} hasSearched={hasSearched}
      onOpenKnowledge={() => navigate('knowledge')}
    />
  )

  const renderGrowth = () => {
    const mergedMap = new Map()
    bugs.forEach((bug) => mergedMap.set(bug.bug_id, bug))
    growthBugs.forEach((bug) => mergedMap.set(bug.bug_id, bug))
    const combinedBugs = Array.from(mergedMap.values())
    const resolvedBugs = growthBugs.length
      ? growthBugs
      : combinedBugs.filter((bug) =>
          ['resolved', 'closed'].includes((bug.resolution_status || bug.status || '').toLowerCase())
          || Boolean(bug.confirmed_resolution),
        )
    const selected = combinedBugs.find((bug) => bug.bug_id === growthSelected)

    const handleSelectGrowthBug = (id) => {
      setGrowthSelected(id)
      const bug = combinedBugs.find((item) => item.bug_id === id)
      setGrowthResolution(bug?.confirmed_resolution || '')
      setGrowthFix(bug?.confirmed_fix_details || '')
      setGrowthRootCause(bug?.confirmed_root_cause || '')
    }

    return (
      <div className="growth-content">
        {authUser?.role !== 'admin' && (
          <Callout>
            Administrator sign-in is required to resolve bugs and approve knowledge base indexing.{' '}
            <button type="button" className="text-button" onClick={() => navigate('auth')}>Go to Settings &amp; Account <Icon name="arrow" size={14} /></button>
          </Callout>
        )}

        <GrowthMetrics stats={stats} resolved={resolvedBugs} submitted={bugs.length} />
        <div className="growth-layout">
          <section className="growth-editor growth-panel">
            <div className="growth-section-title">
              <span className="growth-icon"><Icon name="editFile" size={22} /></span>
              <h2>Submit to Knowledge Base</h2>
            </div>
            {combinedBugs.length ? (
              <>
                <label className="field-label">
                  Submitted bug
                  <select value={growthSelected} onChange={(event) => handleSelectGrowthBug(event.target.value)}>
                    <option value="">Select a bug</option>
                    {combinedBugs.map((bug) => (
                      <option value={bug.bug_id} key={bug.bug_id}>
                        {bug.bug_id} — {bug.title} ({bug.kb_indexed ? 'Indexed' : bug.resolution_status || bug.status || 'new'})
                      </option>
                    ))}
                  </select>
                </label>
                {selected && (
                  <div className="growth-record">
                    <span className="bug-id">{selected.bug_id}</span>
                    <h3>{selected.title}</h3>
                    <p>{selected.description}</p>
                    <div className="bug-meta">
                      <span>Component: {selected.component || 'Unknown'}</span>
                      <span>Status: {selected.resolution_status || selected.status}</span>
                      <span>Approval: {selected.kb_approved ? 'Approved' : 'Pending approval'}</span>
                      <span>Indexing: {selected.kb_indexed ? 'Indexed' : selected.kb_indexing_error ? 'Failed' : 'Not indexed'}</span>
                    </div>
                    {selected.kb_indexing_error && <Callout tone="error"><b>Indexing error:</b> {selected.kb_indexing_error}</Callout>}
                  </div>
                )}
                <label className="field-label">Confirmed resolution<textarea rows="3" value={growthResolution} onChange={(event) => setGrowthResolution(event.target.value)} placeholder="Enter the verified resolution (minimum 10 characters)..." /></label>
                <label className="field-label">Confirmed root cause (optional)<input value={growthRootCause} onChange={(event) => setGrowthRootCause(event.target.value)} placeholder="Enter verified root cause..." /></label>
                <label className="field-label">Confirmed fix details or patch<textarea className="code-input" rows="3" value={growthFix} onChange={(event) => setGrowthFix(event.target.value)} placeholder="Paste confirmed fix details or patch information..." /></label>
                <div className="growth-actions">
                  <button type="button" className="button button-outline" onClick={resolveGrowthBug} disabled={loading || !growthSelected}>Mark resolved</button>
                  <button type="button" className="button button-primary" onClick={approveGrowthBug} disabled={loading || !growthSelected || growthResolution.trim().length < 10}>{loading ? <><span className="spinner" /> Processing…</> : 'Review and approve indexing'}</button>
                </div>
              </>
            ) : (
              <EmptyState icon="database" title="No bug reports available yet" description="Submit a bug report first, then mark it resolved and approve it for indexing." action={<button type="button" className="text-button" onClick={() => navigate('submit')}>Submit a bug <Icon name="arrow" size={15} /></button>} />
            )}
          </section>
          <ApprovalRules stats={stats} />
        </div>
        <GrowthQueue bugs={resolvedBugs} selectedId={growthSelected} onSelect={handleSelectGrowthBug} />
      </div>
    )
  }

  const renderCodeFix = () => (
    <section className="fix-page">
      <CodeFixForm
        mode={codeFixTab} onMode={setCodeFixTab}
        presets={presets} presetId={selectedPreset} onPreset={selectPreset}
        bugs={submittedForFix.length ? submittedForFix : bugs}
        bugId={submittedBugId} onBug={selectSubmittedBugForFix}
        form={codeFixForm} setForm={setCodeFixForm}
        providers={providers} provider={codeFixProvider} onProvider={setCodeFixProvider}
        loading={loading} onGenerate={generateCodeFix}
      />
      {codeFixResult && (
        <div className="codefix-result">
          <div className="codefix-toolbar">
            <div><span className="metric-chip">{codeFixResult.language}</span><span className="metric-chip">{codeFixResult.defect_type}</span>{codeFixResult.affected_file && <span className="metric-chip">{codeFixResult.affected_file}{codeFixResult.line_number ? `:${codeFixResult.line_number}` : ''}</span>}</div>
            <div><button type="button" className="button button-outline" onClick={() => setCodeView(codeView === 'split' ? 'full' : 'split')}>{codeView === 'split' ? 'Full Code Only' : 'Side-by-Side'}</button><button type="button" className="button button-outline" disabled={!codeFixResult.corrected_code?.trim()} onClick={copyFixedCode}>Copy Fixed Code</button><button type="button" className="button button-primary" disabled={!codeFixResult.corrected_code?.trim()} onClick={downloadFixedCode}>Download</button></div>
          </div>
          {codeFixResult.status === 'insufficient_evidence' && <Callout>{codeFixResult.explanation}</Callout>}
          {codeView === 'split'
            ? <div className="code-diff-grid"><div><h3>BEFORE — Original</h3><pre>{codeFixResult.original_code || 'Source code was not supplied.'}</pre></div><div><h3>AFTER — Proposed correction</h3><pre>{codeFixResult.corrected_code || 'No proposed correction generated.'}</pre></div></div>
            : <div className="code-full"><h3>Proposed corrected full implementation</h3><pre>{codeFixResult.corrected_code || 'No proposed correction generated.'}</pre></div>}
          <DiffViewer diffText={codeFixResult.unified_diff} />
          <div className="codefix-explanation"><h3>Why and what changed</h3><p>{codeFixResult.explanation}</p>{codeFixResult.changes?.length > 0 && <ul>{codeFixResult.changes.map((change) => <li key={change}>{change}</li>)}</ul>}<h4>Validation</h4><ul>{codeFixResult.validation_steps?.map((step) => <li key={step}>{step}</li>)}</ul></div>
        </div>
      )}
    </section>
  )

  const renderCouncil = () => (
    <section className="arena">
      <CouncilHeader />
      {authUser?.role !== 'admin' && (
        <Callout>
          Administrator sign-in is required to configure providers, run council evaluations, or view saved evaluation history.{' '}
          <button type="button" className="text-button" onClick={() => navigate('auth')}>Go to Settings &amp; Account <Icon name="arrow" size={14} /></button>
        </Callout>
      )}
      <div className="council-layout">
        <aside className="provider-panel">
          <h2><Icon name="gear" size={25} />Provider setup</h2>
          <label className="field-label">Provider<select value={providerConfig.provider} onChange={(event) => setProviderConfig((previous) => ({ ...previous, provider: event.target.value }))}>{Object.keys(providers).map((provider) => <option value={provider} key={provider}>{provider}</option>)}</select></label>
          {providerConfig.provider !== 'ollama' && <label className="field-label">API key<input type="password" value={providerConfig.api_key} onChange={(event) => setProviderConfig((previous) => ({ ...previous, api_key: event.target.value }))} placeholder="Enter a provider API key" /></label>}
          {(providerConfig.provider === 'ollama' || providerConfig.provider === 'custom') && <label className="field-label">Base URL<input value={providerConfig.base_url} onChange={(event) => setProviderConfig((previous) => ({ ...previous, base_url: event.target.value }))} /></label>}
          <label className="field-label">Model<input value={providerConfig.model} onChange={(event) => setProviderConfig((previous) => ({ ...previous, model: event.target.value }))} /></label>
          <label className="provider-toggle"><input type="checkbox" checked={providerConfig.enabled} onChange={(event) => setProviderConfig((previous) => ({ ...previous, enabled: event.target.checked }))} /> Enabled</label>
          <div className="provider-actions"><button type="button" className="button button-outline" onClick={configureProvider} disabled={loading}>Save</button><button type="button" className="button button-primary" onClick={testProvider} disabled={loading}><Icon name="external" size={16} />Test Connection</button></div>
          <div className="provider-list">{Object.entries(providers).map(([name, status]) => <label key={name} className="provider-row"><input type="checkbox" checked={selectedProviders.includes(name)} disabled={!status.available} onChange={(event) => setSelectedProviders((previous) => event.target.checked ? [...previous, name] : previous.filter((item) => item !== name))} /><span><b>{name}</b><small>{status.available ? `Configured · ${status.model || 'default model'}` : !status.configured ? 'Not configured' : status.enabled ? 'Configured but not tested' : 'Disabled'}</small></span></label>)}</div>
        </aside>
        <div className="council-main">
          <form className="arena-form" onSubmit={runCouncilEvaluation}>
            <h2 className="arena-band"><Icon name="file" size={24} />Bug evaluation input</h2>
            <div className="arena-fields">
              <label className="field-label"><span><Icon name="tag" />Bug title</span><input value={councilForm.title} onChange={(event) => setCouncilForm((previous) => ({ ...previous, title: event.target.value }))} /></label>
              <label className="field-label"><span><Icon name="code" />Language</span><select value={councilForm.language} onChange={(event) => setCouncilForm((previous) => ({ ...previous, language: event.target.value }))}>{['Python', 'Java', 'JavaScript', 'TypeScript', 'C', 'C++', 'C#', 'SQL', 'Unknown'].map((language) => <option key={language}>{language}</option>)}</select></label>
              <label className="field-label"><span><Icon name="alert" />Error message</span><input value={councilForm.error_message} onChange={(event) => setCouncilForm((previous) => ({ ...previous, error_message: event.target.value }))} placeholder="Optional error message" /></label>
              <label className="field-label field-full"><span><Icon name="list" />Description</span><textarea rows="4" value={councilForm.description} onChange={(event) => setCouncilForm((previous) => ({ ...previous, description: event.target.value }))} /></label>
              <div className="field-label field-full">
                <label htmlFor="arena-code"><Icon name="code" />Original source code</label>
                <CouncilSource value={councilForm.original_code} language={councilForm.language}
                  onChange={(event) => {
                    const original_code = event.target.value
                    setCouncilForm(previous => ({ ...previous, original_code }))
                  }} />
              </div>
            </div>
            <div className="provider-actions"><button type="submit" className="button button-primary" disabled={loading || !selectedProviders.length}>{loading ? <><span className="spinner" /> Evaluating…</> : <><Icon name="play" />Run Council Evaluation</>}</button><button type="button" className="button button-outline" onClick={runCouncilDebate} disabled={loading || !selectedProviders.length}><Icon name="people" />Run Bounded Debate</button></div>
          </form>
          <section className="evaluation-history">
            <div className="arena-band">
              <h2><Icon name="clock" size={23} />Previous evaluations</h2>
              <button type="button" className="text-button" onClick={loadEvaluationHistory}><Icon name="refresh" size={17} />Refresh</button>
            </div>
            {evaluationHistory.length ? evaluationHistory.map((item) => (
              <button type="button" className="history-evaluation-row" key={item.evaluation_id} onClick={() => reopenEvaluation(item.evaluation_id)}>
                <span><b>{item.evaluation_id}</b><small>{item.created_at?.replace('T', ' ').slice(0, 19)}</small></span>
                <span>{item.participants?.join(', ') || 'No providers'}</span>
                <span>{item.consensus?.agreement_percentage == null ? item.consensus?.status || 'Evaluation' : `${item.consensus.agreement_percentage}% agreement`}</span>
              </button>
            )) : <EmptyState compact icon="sparkles" description="No saved evaluations." />}
          </section>
          {evaluation ? (
            <>
              <section className="consensus-panel"><span className="eyebrow">COUNCIL VERDICT</span><h3>{evaluation.consensus.status === 'single_model_assessment' ? 'Single-model assessment' : 'Multi-model consensus'}</h3><div className="consensus-grid"><span><small>Severity</small><b>{evaluation.consensus.final_severity}</b></span><span><small>Priority</small><b>{evaluation.consensus.final_priority}</b></span><span><small>Agreement</small><b>{evaluation.consensus.agreement_percentage == null ? 'Not applicable' : `${evaluation.consensus.agreement_percentage}%`}</b></span></div><p>{evaluation.consensus.consensus_explanation}</p><p><b>Disagreement:</b> {evaluation.consensus.disagreement_summary}</p></section>
              <div className="scorecard-grid">{evaluation.scorecards.map((card) => <article className={`scorecard ${card.execution_status}`} key={`${card.provider}-${card.model || 'none'}`}><div className="scorecard-header"><div><strong>{card.provider}</strong><small>{card.model || 'No model response'}</small></div><span>{card.execution_status}</span></div><div className="scorecard-facts"><span><small>Severity</small><b>{card.severity || 'Unknown'}</b></span><span><small>Priority</small><b>{card.priority || 'Unknown'}</b></span><span><small>Confidence</small><b>{card.confidence_score == null ? 'Not reported' : `${Math.round(card.confidence_score * 100)}%`}</b></span></div><h4>Root cause</h4><p>{card.root_cause_diagnosis || 'No usable diagnosis.'}</p><h4>Recommended fix</h4><p>{card.recommended_fix || 'No recommendation.'}</p>{card.proposed_code_patch && <pre>{card.proposed_code_patch}</pre>}<small>{card.response_time_ms} ms</small></article>)}</div>
            </>
          ) : null}
        </div>
      </div>
    </section>
  )

  const renderPage = () => {
    switch (activePage) {
      case 'submit': return <SubmitBug form={form} onChange={handleInputChange} onSubmit={handleSubmit} onFile={handleBugFile} loading={loading} />
      case 'history': return renderHistory()
      case 'bug-detail': return renderBugDetail()
      case 'codefix': return renderCodeFix()
      case 'council': return renderCouncil()
      case 'analytics': return <Analytics data={analytics} filters={analyticsFilters} setFilters={setAnalyticsFilters} load={loadAnalytics} loading={loading} />
      case 'knowledge': return renderKnowledge()
      case 'growth': return renderGrowth()
      case 'search': return renderSearch()
      case 'evaluation': return <EvaluationPage summary={evaluationSummary} />
      case 'architecture': return <ArchitecturePage />
      case 'system': return <SystemInfoPage systemInfo={systemInfo} loading={loading || refreshingSystem} onRefresh={refreshSystemInfo} />
      case 'auth': return <AccountSettingsPage authUser={authUser} loading={loading} onUpdatePreferences={handleUpdatePreferences} onChangePassword={handleChangePassword} onLogout={logout} />
      default: return renderDashboard()
    }
  }

  // Login-first gate for unauthenticated users
  if (restoring) return <main role="status">Checking session…</main>
  if (!authUser) {
    return (
      <>
        {notification && (
          <div className={`notification notification-${notification.type}`} role="status">
            <span className="notification-icon"><Icon name={notification.type === 'error' ? 'alert' : 'check'} size={17} /></span>
            <span>{notification.message}</span>
            <button type="button" aria-label="Dismiss notification" onClick={() => setNotification(null)}><Icon name="close" size={16} /></button>
          </div>
        )}
        <AuthScreen
          mode={authMode}
          setMode={setAuthMode}
          loading={loading}
          onLogin={handleLogin}
          onRegister={handleRegister}
          onForgotPassword={handleForgotPassword}
          onResetPassword={handleResetPassword}
          initialResetToken={initialResetToken}
        />
      </>
    )
  }

  const pageHeading = {
    'bug-detail': null,
    search: <SearchTitle />,
    auth: <SystemTitle icon="gear" title={pageTitles.auth}>Manage your profile, workspace preferences, password security, and session settings.</SystemTitle>,
    architecture: <SystemTitle icon="box" title={pageTitles.architecture}>How the intelligent bug diagnosis platform is structured and what each layer does.</SystemTitle>,
    system: <SystemTitle icon="info" title={pageTitles.system}>Platform health, storage connectivity, embedding configuration and LLM provider availability.</SystemTitle>,
    council: null,
  }

  return (
    <div className="app-shell" data-sidebar-theme={preferences?.sidebar_theme === 'light' ? 'light' : 'dark'}>
      <Sidebar activePage={activePage} navigate={navigate} user={authUser} bugCount={bugs.length}
        open={mobileNavOpen} onClose={() => setMobileNavOpen(false)} />

      <main className={`main-panel ${panelStyles[activePage] || ''}`}>
        <header className="topbar">
          <div className="topbar-left">
            <button type="button" className="menu-toggle" aria-label="Open navigation" aria-controls="workspace-sidebar" aria-expanded={mobileNavOpen} onClick={() => setMobileNavOpen(true)}><Icon name="menu" /></button>
            {activePage === 'growth' ? (
              <GrowthHeader loading={loading} onRefresh={() => Promise.all([loadGrowthBugs(), loadKnowledgeStats(), loadBugs()])} />
            ) : (
            <div><div className="breadcrumb"><span>Workspace</span><span>/</span>{activePage === 'bug-detail' ? <h1>{pageTitles[activePage]}</h1> : <strong>{activePage === 'analytics' ? 'Analytics' : pageTitles[activePage]}</strong>}</div>
              {activePage in pageHeading ? pageHeading[activePage] : <h1>{pageTitles[activePage]}</h1>}
              {activePage === 'evaluation' && <p>Metrics from the labeled M2 benchmark dataset and the seeded duplicate detection suite.</p>}
              {activePage === 'knowledge' && <p>Browse indexed historical defects, root causes, and resolutions, or import new CSV/JSON datasets.</p>}
              {activePage === 'analytics' && <p>Analyze defect trends, recurring patterns, and root causes from submitted bug reports.</p>}</div>
            )}
          </div>
          {activePage !== 'growth' && <div className="topbar-actions">
            <span className="connection-indicator"><i /> {activePage === 'analytics' ? 'Active' : authUser.role === 'admin' ? 'Admin' : 'Standard'} · {authUser.username}</span>
            <button type="button" className="button button-primary topbar-cta" onClick={() => navigate('submit')}><Icon name="plus" size={16} /><span>New bug report</span></button>
            {activePage === 'evaluation' && (
              <button type="button" className="button eval-refresh" onClick={loadEvaluationSummary} disabled={loading || refreshingMetrics}>
                <Icon name="refresh" /> {refreshingMetrics ? 'Refreshing metrics...' : 'Refresh metrics'}
              </button>
            )}
          </div>}
        </header>
        {notification && (
          <div className={`notification notification-${notification.type}`} role="status">
            <span className="notification-icon"><Icon name={notification.type === 'error' ? 'alert' : 'check'} size={17} /></span>
            <span>{notification.message}</span>
            <button type="button" aria-label="Dismiss notification" onClick={() => setNotification(null)}><Icon name="close" size={16} /></button>
          </div>
        )}
        <div className={`page-view ${activePage === 'dashboard' ? 'dashboard-view' : ''}`}>{renderPage()}</div>
        <footer className="app-footer"><span>Intelligent Bug Diagnosis <i /> Workspace</span><span>Local-first five-agent RAG intelligence</span></footer>
      </main>

      <Modal
        open={Boolean(deleteTargetBug)}
        title={`Delete ${deleteTargetBug?.bug_id || 'bug report'}?`}
        onClose={() => setDeleteTargetBug(null)}
        footer={(
          <div className="provider-actions">
            <button type="button" className="button button-outline" onClick={() => setDeleteTargetBug(null)}>Cancel</button>
            <button type="button" className="button button-danger" onClick={confirmDeleteBug} disabled={loading}>Delete report</button>
          </div>
        )}
      >
        <p className="muted-copy">This permanently removes <b>{deleteTargetBug?.title}</b> from SQLite. Historical KB records remain intact.</p>
      </Modal>

      <Modal
        open={Boolean(selectedKbRecord)}
        title={selectedKbRecord ? `${selectedKbRecord.bug_id} — ${selectedKbRecord.title}` : ''}
        onClose={() => setSelectedKbRecord(null)}
      >
        {selectedKbRecord && (
          <div className="auth-form-stack">
            <div className="bug-meta">
              <span>Component: <b>{selectedKbRecord.component}</b></span>
              <span>Severity: <b>{selectedKbRecord.severity}</b></span>
              <span>Source: <b>{selectedKbRecord.source}</b></span>
              <span>Chunks: <b>{selectedKbRecord.chunk_count}</b></span>
            </div>
            <div><strong>Description</strong><p className="muted-copy">{selectedKbRecord.description || 'No description recorded.'}</p></div>
            <div><strong>Confirmed Root Cause</strong><p className="muted-copy">{selectedKbRecord.confirmed_root_cause || 'Not separately recorded.'}</p></div>
            <div><strong>Resolution</strong><p className="muted-copy">{selectedKbRecord.resolution || 'No resolution recorded.'}</p></div>
            {selectedKbRecord.source_url && <a href={selectedKbRecord.source_url} target="_blank" rel="noreferrer" className="text-button">External issue reference</a>}
          </div>
        )}
      </Modal>
    </div>
  )
}

export default App
