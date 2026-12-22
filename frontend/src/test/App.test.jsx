import React from 'react'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'

function jsonResponse(payload, status = 200) {
  return Promise.resolve({
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
  })
}

const sampleBug = {
  bug_id: 'BUG-500',
  title: 'Pool exhaustion',
  description: 'Database pool exhausted under concurrency.',
  component: 'Database',
  severity: 'high',
  priority: 'high',
  status: 'resolved',
  resolution_status: 'resolved',
  confirmed_resolution: 'Release connection in finally block.',
  kb_approved: true,
  kb_indexed: true,
  analysis_status: 'completed',
  expected_behavior: 'Connections return to pool.',
  actual_behavior: 'Pool blocks all requests.',
  triage_analysis: { severity: 'high', priority: 'high', affected_component: 'Database', confidence_score: 0.88, reasoning: 'High impact database error.' },
  log_analysis: { status: 'completed', exception_type: 'TimeoutError', error_message: 'pool exhausted', failure_point: { file_name: 'db.py', class_name: null, method_name: 'acquire', line_number: 42 }, affected_code_path: ['acquire'], confidence_score: 0.92 },
  root_cause_analysis: { status: 'completed', confidence_score: 0.82, explanation: 'Hypotheses separated from evidence.', root_cause_hypotheses: [{ hypothesis: 'Pool leak', explanation: 'Missing release', confidence_score: 0.8 }], supporting_evidence: [{ bug_id: 'HIST-1', title: 'Prior pool leak', resolution: 'Close in finally', similarity_score: 0.85 }], historical_bug_ids: ['HIST-1'], reasoning: { agent_generated_reasoning: ['Exception: TimeoutError'] } },
  duplicate_detection: { duplicate_status: 'Related Issue', is_duplicate: false, similarity_score: 0.68, explanation: 'Related match found.', matching_bugs: [{ bug_id: 'HIST-1', title: 'Prior pool leak', similarity_score: 0.68, historical_resolution: 'Close in finally' }] },
  remediation: { status: 'partial', confidence_score: 0.8, explanation: 'Recommendations are evidence-based suggestions, not verified fixes.', recommendations: [{ recommendation_description: 'Release connection in finally', implementation_guidance: 'Wrap acquire() in try/finally', evidence_type: 'historical_evidence', supporting_historical_bugs: ['HIST-1'], validation_steps: ['Run pool test'], confidence_score: 0.8 }] },
}

function mockAuthenticatedFetch(user = { id: 1, username: 'alice', full_name: 'Alice Admin', email: 'alice@example.com', role: 'admin', is_active: true, preferences: {} }) {
  global.fetch = vi.fn((url) => {
    const u = String(url)
    if (u.includes('/api/auth/me')) return jsonResponse({ user })
    if (u.includes('/api/analytics/defects')) return jsonResponse({ total_bugs: 1, languages: ['Python'], unique_patterns: 1, severity: { high: 1 }, priority: { high: 1 }, components: { Database: 1 }, exceptions: { TimeoutError: 1 }, duplicate_statuses: { 'Related Issue': 1 }, duplicate_clusters: [], historical_summary: { record_count: 12, chunk_count: 48, collection_name: 'historical_bug_reports' }, insufficient_data: false })
    if (u.includes('/api/code-fix/presets')) return jsonResponse({ presets: [{ id: 'python-null', language: 'Python', title: 'Python null guard', original_code: 'print(profile.name)', defect_type: 'Null reference' }] })
    if (u.includes('/api/code-fix/submitted-bugs')) return jsonResponse([sampleBug])
    if (u.includes('/api/llm/providers')) return jsonResponse({ providers: { ollama: { provider: 'ollama', enabled: true, configured: false, available: false } } })
    if (u.includes('/api/llm/evaluations')) return jsonResponse([])
    if (u.includes('/api/knowledge-growth')) return jsonResponse([sampleBug])
    if (u.includes('/api/knowledge-base/stats')) return jsonResponse({ record_count: 12, chunk_count: 48, collection_name: 'historical_bug_reports' })
    if (u.includes('/api/knowledge-base/records')) return jsonResponse({ total: 1, records: [{ bug_id: 'HIST-1', title: 'Prior pool leak', component: 'Database', severity: 'high', source: 'synthetic', resolution: 'Close in finally', chunk_count: 3 }] })
    if (u.includes('/api/evaluation/summary')) return jsonResponse({ m2_benchmark_size: 16, m2_metrics: { severity: { correct: 15, total: 15, accuracy: 1.0 } }, m2_cases: [{ id: 'EVAL-01', language: 'Python', title: 'Login fail', expected_severity: 'critical', predicted_severity: 'critical', expected_exception: 'AuthenticationError', predicted_exception: 'AuthenticationError', passed: true }], duplicate_classification: { correct: 6, total: 6, accuracy: 1.0 }, knowledge_base: { record_count: 12 }, submitted_bugs_analyzed: 1, submitted_bugs_total: 1 })
    if (u.includes('/api/system-info')) return jsonResponse({ project: 'Intelligent Bug Diagnosis Platform', version: '1.0.0', database: 'SQLite', database_connected: true, vector_store: 'ChromaDB', embedding_model: 'all-MiniLM-L6-v2', knowledge_base: { record_count: 12, chunk_count: 48 }, smtp_configured: false, llm_providers: { ollama: { enabled: true, configured: false, available: false } } })
    if (u.includes('/api/bugs')) return jsonResponse([sampleBug])
    return jsonResponse({})
  })
}

beforeEach(() => {
  window.localStorage.clear()
  window.sessionStorage.clear()
  vi.restoreAllMocks()
  mockAuthenticatedFetch()
})

describe('BugSense Login-First & Enterprise SaaS Navigation', () => {
  it('shows Login screen first for unauthenticated users and blocks dashboard access', async () => {
    global.fetch.mockImplementationOnce(() => jsonResponse({}, 401))
    render(<App />)
    expect(await screen.findByRole('heading', { name: /Sign in to your workspace/i })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Overview Dashboard/i })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab', { name: /Create account/i }))
    expect(screen.getByRole('heading', { name: /Create an account/i })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab', { name: /Recover/i }))
    expect(screen.getByRole('heading', { name: /Forgot password/i })).toBeInTheDocument()
  })

  it('distinguishes invalid credentials from an unreachable API', async () => {
    global.fetch.mockImplementationOnce(() => jsonResponse({}, 401))
      .mockImplementationOnce(() => jsonResponse({ detail: 'Invalid username/email or password.' }, 401))
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
    render(<App />)
    fireEvent.change(await screen.findByPlaceholderText(/or username/), { target: { value: 'alice' } })
    fireEvent.change(screen.getByPlaceholderText('Enter your password'), { target: { value: 'wrong' } })
    const submit = screen.getByRole('button', { name: 'Sign in' })
    fireEvent.click(submit)
    expect(await screen.findByText('Invalid username/email or password.')).toBeInTheDocument()
    fireEvent.click(submit)
    expect(await screen.findByText(/Cannot reach the API/)).toBeInTheDocument()
  })

  it('submits issue details and handles file drops independently of manual validation', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: /^Submit Bug$/i }))
    const file = new File(['Test error'], 'sample.log', { type: 'text/plain' })
    global.fetch.mockImplementationOnce(() => jsonResponse({ detail: 'Upload test failed' }, 400))
    fireEvent.drop(screen.getByText('Upload a log or report file'), { dataTransfer: { files: [file] } })
    expect(await screen.findByText('Upload test failed')).toBeInTheDocument()
    const upload = global.fetch.mock.calls.find(([url]) => url === '/api/bugs/upload')
    expect(upload[1].body.get('file').name).toBe('sample.log')
    fireEvent.change(screen.getByLabelText(/Bug title/), { target: { value: sampleBug.title } })
    fireEvent.change(screen.getByLabelText(/Description/), { target: { value: sampleBug.description } })
    fireEvent.change(screen.getByLabelText(/Reported priority/), { target: { value: 'urgent' } })
    global.fetch.mockImplementationOnce(() => jsonResponse(sampleBug))
    fireEvent.click(screen.getByRole('button', { name: /Submit & diagnose/i }))
    expect(await screen.findByText(/BUG-500 submitted and diagnosed/)).toBeInTheDocument()
    const post = global.fetch.mock.calls.find(([url, options]) => url === '/api/bugs' && options.method === 'POST')
    expect(JSON.parse(post[1].body)).toMatchObject({ title: sampleBug.title, description: sampleBug.description, priority: 'urgent' })
  })

  it('generates proposals in each mode without leaking the previous preset ID', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: /Code Fix & Diff/i }))
    async function propose(expected) {
      global.fetch.mockImplementationOnce(() => jsonResponse({ language: 'Python', corrected_code: 'pass\n', unified_diff: '--- before\r\n+++ after\r\n@@ -1 +1 @@\r\n---i\r\n+++i\r\n' }))
      fireEvent.click(screen.getByRole('button', { name: /Analyze and Generate/ }))
      await screen.findByRole('button', { name: /Analyze and Generate/ })
      const [url, options] = global.fetch.mock.calls.at(-1)
      expect(url).toBe('/api/code-fix/generate')
      expect(JSON.parse(options.body)).toMatchObject(expected)
      expect(screen.getByText('Unified diff')).toBeInTheDocument()
    }
    await screen.findByRole('option', { name: /Python null guard/ })
    fireEvent.change(screen.getByRole('combobox', { name: 'Preset' }), { target: { value: 'python-null' } })
    await propose({ input_mode: 'preset', preset_id: 'python-null', original_code: 'print(profile.name)' })
    fireEvent.click(screen.getByRole('button', { name: 'From Submitted Bugs' }))
    fireEvent.change(screen.getByRole('combobox', { name: 'Submitted bug' }), { target: { value: sampleBug.bug_id } })
    await propose({ input_mode: 'submitted', preset_id: null, title: sampleBug.title, affected_file: 'db.py' })
    fireEvent.click(screen.getByRole('button', { name: 'Custom Bug Input' }))
    fireEvent.change(screen.getByLabelText('Original source code'), { target: { value: 'print(1)' } })
    expect(screen.getByLabelText('Affected file')).toHaveValue('')
    expect(screen.queryByText('Unified diff')).not.toBeInTheDocument()
    await propose({ input_mode: 'custom', preset_id: null, original_code: 'print(1)', line_number: null })
    expect(screen.getByText('---i')).toHaveClass('diff-del')
    expect(screen.getByText('+++i')).toHaveClass('diff-add')
    expect(screen.getByText('+++ after')).toHaveClass('diff-hunk')
    fireEvent.click(screen.getByRole('button', { name: 'Full Code Only' }))
    expect(screen.getByText('pass').textContent).toBe('pass\n')
    const writeText = vi.fn().mockResolvedValue(undefined)
    const createObjectURL = vi.fn(() => 'blob:test')
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    vi.stubGlobal('URL', class extends URL {
      static createObjectURL = createObjectURL
      static revokeObjectURL = vi.fn()
    })
    try {
      fireEvent.click(screen.getByRole('button', { name: 'Copy Fixed Code' }))
      expect(writeText).toHaveBeenCalledWith('pass\n')
      fireEvent.click(screen.getByRole('button', { name: 'Download' }))
      expect(click.mock.instances[0].download).toBe('proposed-fix.py')
      const reader = new FileReader()
      const text = new Promise(resolve => { reader.onload = () => resolve(reader.result) })
      reader.readAsText(createObjectURL.mock.calls[0][0])
      expect(await text).toBe('pass\n')
    } finally {
      vi.unstubAllGlobals()
      click.mockRestore()
    }
  })

  it('disables both exports when a correction is unavailable', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: /Code Fix & Diff/i }))
    await screen.findByRole('option', { name: /Python null guard/ })
    fireEvent.click(screen.getByRole('button', { name: 'Custom Bug Input' }))
    fireEvent.change(screen.getByLabelText('Original source code'), { target: { value: 'unsupported()' } })
    global.fetch.mockImplementationOnce(() => jsonResponse({
      status: 'insufficient_evidence', explanation: 'No supported correction.', corrected_code: '', unified_diff: '',
    }))
    fireEvent.click(screen.getByRole('button', { name: /Analyze and Generate/ }))
    expect(await screen.findByRole('button', { name: 'Copy Fixed Code' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Download' })).toBeDisabled()
    expect(screen.queryByText('Unified diff')).not.toBeInTheDocument()
  })

  it('keeps Council source editable as plain code and requires a tested provider', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: /Multi-LLM Council/i }))
    const editor = await screen.findByLabelText('Original source code')
    const source = 'def check(x):\n    return x < 5 and x > 0\n'
    fireEvent.change(editor, { target: { value: source } })
    fireEvent.change(screen.getByLabelText('Language'), { target: { value: 'JavaScript' } })
    expect(editor).toHaveValue(source)
    expect(document.querySelector('.arena-lines')).toHaveTextContent('1 2 3')
    expect(screen.getByRole('button', { name: 'Run Council Evaluation' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Run Bounded Debate' })).toBeDisabled()
  })

  it('shows permission and validation errors from Test Connection without an undefined status', async () => {
    mockAuthenticatedFetch({ id: 23, username: 'standard_tester', role: 'user', preferences: {} })
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: /Multi-LLM Council/i }))
    await screen.findByRole('option', { name: 'ollama' })
    const test = screen.getByRole('button', { name: 'Test Connection' })
    global.fetch.mockImplementationOnce(() => jsonResponse({ detail: 'Administrator access required.' }, 403))
    fireEvent.click(test)
    expect(await screen.findByText('Administrator access required.')).toBeInTheDocument()
    expect(screen.queryByText(/Provider status: undefined/)).not.toBeInTheDocument()
    global.fetch.mockImplementationOnce(() => jsonResponse({ detail: [{ loc: ['body', 'provider'], msg: 'Invalid provider' }] }, 422))
    fireEvent.click(test)
    expect(await screen.findByText('provider: Invalid provider')).toBeInTheDocument()
  })

  it('filters defect analytics by period and language and resets the query', async () => {
    render(<App />)
    await screen.findByRole('heading', { name: /Welcome back, Alice Admin/i })
    fireEvent.click(screen.getByRole('button', { name: /Defect Pattern Analytics/i }))
    expect(await screen.findByText('Unique patterns')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Evaluation period'), { target: { value: '30' } })
    fireEvent.change(screen.getByLabelText('Language'), { target: { value: 'Python' } })
    fireEvent.click(screen.getByRole('button', { name: 'Apply Filters' }))
    await screen.findByRole('button', { name: 'Apply Filters' })
    const query = () => fetch.mock.calls.map(([url]) => String(url)).filter(url => url.includes('/analytics/defects')).at(-1)
    expect(query()).toContain('language=Python')
    expect(query()).toContain('date_from=')
    expect(query()).toContain('date_to=')
    fireEvent.click(screen.getByRole('button', { name: 'Reset' }))
    await screen.findByRole('button', { name: 'Apply Filters' })
    expect(query()).toMatch(/defects[?]$/)
  })

  it('filters historical defects, inspects a match and imports the selected CSV', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: /Historical Knowledge Base/i }))
    expect(await screen.findByText('HIST-1')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Component'), { target: { value: 'Database' } })
    fireEvent.change(screen.getByLabelText('Source'), { target: { value: 'synthetic' } })
    fireEvent.click(screen.getByRole('button', { name: 'Filter' }))
    expect(global.fetch).toHaveBeenCalledWith(
      '/api/knowledge-base/records?limit=15&offset=0&component=Database&source=synthetic',
      expect.anything(),
    )
    fireEvent.click(screen.getByRole('button', { name: 'Inspect' }))
    expect(screen.getByRole('dialog', { name: /HIST-1/ })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Close dialog' }))

    const submit = screen.getByRole('button', { name: 'Import dataset' })
    expect(submit).toBeDisabled()
    const csv = new File(['bug_id,title\nTEST-1,Test'], 'sample.csv', { type: 'text/csv' })
    fireEvent.change(screen.getByLabelText('Choose a dataset to import'), { target: { files: [csv] } })
    expect(screen.getByText('sample.csv')).toBeInTheDocument()
    global.fetch.mockImplementationOnce(() => jsonResponse({ imported_records: 1, indexed_chunks: 2 }))
    fireEvent.click(submit)
    const upload = global.fetch.mock.calls.find(([url]) => url === '/api/knowledge-base/import')[1]
    expect(upload.body.get('file_format')).toBe('csv')
    expect(upload.body.get('file').name).toBe(csv.name)
    expect(await screen.findByText('Imported 1 records (2 chunks).')).toBeInTheDocument()
    expect(submit).toBeDisabled()
  })

  it('pages the resolved queue and loads the selected bug for review', async () => {
    const previous = global.fetch.getMockImplementation()
    const queue = Array.from({ length: 9 }, (_, index) => ({
      ...sampleBug,
      bug_id: 'TEST-' + index,
      confirmed_resolution: 'Verified resolution ' + index,
      kb_approved: index < 8,
      kb_indexed: index < 8,
    }))
    global.fetch.mockImplementation((url, options) =>
      url === '/api/knowledge-growth' ? jsonResponse(queue) : previous(url, options))
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Knowledge Base Growth' }))
    expect(await screen.findByText('8 / 9')).toBeInTheDocument()
    expect(screen.getByText('Page 1 of 2 (9 total)')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
    const approve = screen.getByRole('button', { name: 'Review and approve indexing' })
    expect(approve).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: /TEST-8.*Pending approval/i }))
    expect(screen.getByLabelText('Confirmed resolution')).toHaveValue('Verified resolution 8')
    expect(approve).toBeEnabled()
    fireEvent.change(screen.getByLabelText('Confirmed resolution'), { target: { value: 'short' } })
    expect(approve).toBeDisabled()
  })

  it('shows the indexed count and links to the Knowledge Base before searching', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Semantic Search' }))
    expect(await screen.findByText('Searching 12 indexed historical records')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Go to Knowledge Base' }))
    expect(await screen.findByText('HIST-1')).toBeInTheDocument()
  })

  it('sends a semantic query and replaces previous matches when no defects match', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Semantic Search' }))
    const query = screen.getByLabelText('Describe the bug or symptoms')
    const run = screen.getByRole('button', { name: 'Run search' })
    fireEvent.change(query, { target: { value: '   ' } })
    expect(run).toBeDisabled()
    fireEvent.change(query, { target: { value: 'Pool retries' } })
    global.fetch.mockImplementationOnce(() => jsonResponse({ results: [
      { bug_id: 'HIST-2', title: 'Pool timeout', similarity_score: 0.86, resolution: 'Release connections' },
    ] }))
    fireEvent.click(run)
    expect(await screen.findByText('Pool timeout')).toBeInTheDocument()
    expect(global.fetch).toHaveBeenCalledWith('/api/knowledge-base/search', expect.objectContaining({
      method: 'POST', body: JSON.stringify({ query: 'Pool retries', limit: 6 }),
    }))
    expect(screen.getByText('86%')).toBeInTheDocument()
    expect(screen.getByText('Release connections')).toBeInTheDocument()
    fireEvent.change(query, { target: { value: 'Something different' } })
    global.fetch.mockImplementationOnce(() => jsonResponse({ results: [] }))
    fireEvent.click(run)
    expect(await screen.findByText('No similar issues found')).toBeInTheDocument()
    expect(screen.queryByText('Pool timeout')).not.toBeInTheDocument()
  })

  it('opens the dashboard report in Bug History and keeps detailed diagnosis available', async () => {
    render(<App />)
    const recent = await screen.findByRole('button', { name: /Pool exhaustion/i })
    const sidebar = within(screen.getByRole('navigation', { name: 'Main navigation' }))
    expect(sidebar.getByRole('button', { current: 'page' })).toHaveTextContent('Overview Dashboard')
    const history = sidebar.getByRole('button', { name: /Bug History 1/ })
    expect(screen.getByText('1 diagnosed · 0 pending/partial')).toBeInTheDocument()
    expect(screen.getByText('88%')).toBeInTheDocument()
    expect(screen.getByText('48 indexed chunks')).toBeInTheDocument()
    expect(screen.getByText('1 total')).toBeInTheDocument()
    fireEvent.click(recent)
    expect(history).toHaveAttribute('aria-current', 'page')
    expect(await screen.findByRole('heading', { name: 'Bug History', level: 1 })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Pool exhaustion/i })).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText('Bug Triage Output')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'View Diagnosis' }))
    expect(await screen.findByRole('heading', { name: 'Bug Diagnosis Details' })).toBeInTheDocument()
    expect(sidebar.getByRole('button', { current: 'page' })).toBe(history)
    expect(screen.getByText(/Confidence 92%/i)).toBeInTheDocument()
  })

  it('keeps the full findings, evidence, retry and code fix actions on the selected report', async () => {
    const previous = global.fetch.getMockImplementation()
    const report = {
      ...sampleBug, bug_id: 'BUG-501', title: 'Retry analysis behavior',
      source_code: 'def retry():\n    pool.acquire()', error_logs: 'Timeout in worker', stack_trace: 'Trace line 42',
      steps_to_reproduce: '1. Start worker\n2. Retry request',
      confirmed_fix_details: 'Use a context manager.',
      analysis_status: 'partial', agent_failures: [{ agent: 'Triage', error: 'Request interrupted' }],
    }
    let retried = false
    global.fetch.mockImplementation((url, options) => {
      if (url === '/api/bugs/BUG-501/analysis/retry' && options.method === 'POST') {
        retried = true
        return jsonResponse({})
      }
      if (url === '/api/bugs' || url === '/api/code-fix/submitted-bugs') {
        return jsonResponse([sampleBug, retried ? { ...report, analysis_status: 'completed', agent_failures: [] } : report])
      }
      return previous(url, options)
    })
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: /Retry analysis behavior/ }))
    const viewReport = () => {
      const row = screen.getByRole('button', { name: /Retry analysis behavior/ }).closest('article')
      fireEvent.click(within(row).getByRole('button', { name: 'View Diagnosis' }))
    }
    viewReport()
    expect(screen.getByRole('heading', { name: report.title })).toBeInTheDocument()
    expect(screen.getAllByRole('heading', { name: /^Agent [1-5] ·/ })).toHaveLength(5)
    expect(screen.getByRole('alert')).toHaveTextContent('Request interrupted')
    expect(screen.getByText('Retry request')).toBeInTheDocument()
    expect(screen.getByText('Use a context manager.')).toBeInTheDocument()
    expect(screen.getByText('Run pool test')).toBeInTheDocument()
    for (const label of ['Summary', 'Diagnosis', 'Agent Views', 'Historical Evidence', 'Resolution', 'Code & Files']) {
      const button = screen.getByRole('button', { name: label })
      fireEvent.click(button)
      expect(button).toHaveAttribute('aria-current', 'location')
      expect(document.getElementById(button.getAttribute('aria-controls'))).toHaveFocus()
    }
    fireEvent.click(screen.getByRole('button', { name: 'View evidence for HIST-1' }))
    expect(document.activeElement).toHaveTextContent('Close in finally')
    fireEvent.click(screen.getByRole('button', { name: 'Retry Analysis' }))
    expect(await screen.findByText(/Re-ran diagnosis pipeline for BUG-501/)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Back' }))
    expect(screen.getByRole('button', { name: /Retry analysis behavior/ })).toHaveAttribute('aria-expanded', 'true')
    viewReport()
    fireEvent.click(screen.getByRole('button', { name: 'Open Code Fix' }))
    expect(screen.getByLabelText('Submitted bug')).toHaveValue('BUG-501')
    expect(screen.getByLabelText('Original source code')).toHaveValue(report.source_code)
  })

  it('opens the exact recent report despite duplicate titles, compact mode, pagination and old filters', async () => {
    mockAuthenticatedFetch({ id: 1, username: 'alice', role: 'user', preferences: { compact_view: true } })
    const previous = global.fetch.getMockImplementation()
    const reports = Array.from({ length: 12 }, (_, i) => ({
      ...sampleBug,
      bug_id: 'BUG-' + (100 + i),
      title: 'Retry analysis behavior',
      created_at: new Date(Date.UTC(2026, 11, 20 - i)).toISOString(),
      triage_analysis: { ...sampleBug.triage_analysis, reasoning: 'Reason for report ' + i },
    }))
    global.fetch.mockImplementation((url, options) => url === '/api/bugs' ? jsonResponse(reports) : previous(url, options))
    render(<App />)
    const click = name => fireEvent.click(screen.getByRole('button', { name }))
    await screen.findByRole('button', { name: /BUG-102/ })
    click('View all')
    expect(screen.queryByText('Bug Triage Output')).not.toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Sort bugs'), { target: { value: 'oldest' } })
    click('Overview Dashboard')
    click(/BUG-102/)
    expect(screen.getByText('Page 2 of 2 (12 total)')).toBeInTheDocument()
    expect(screen.getByText('Reason for report 2')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Retry analysis behavior/, expanded: true })).toHaveFocus()

    fireEvent.change(screen.getByLabelText('Search bugs'), { target: { value: 'BUG-102' } })
    click('Overview Dashboard')
    click(/BUG-104/)
    expect(screen.getByLabelText('Search bugs')).toHaveValue('')
    expect(screen.getByText('Page 1 of 2 (12 total)')).toBeInTheDocument()
    expect(screen.getByText('Reason for report 4')).toBeInTheDocument()
    expect(screen.queryByText('Reason for report 2')).not.toBeInTheDocument()
    click('Overview Dashboard')
    click('View all')
    expect(screen.queryByText('Bug Triage Output')).not.toBeInTheDocument()
  })

  it('navigates submission, bug history and diagnosis details when authenticated', async () => {

    render(<App />)
    expect(await screen.findByRole('heading', { name: /Welcome back, Alice Admin/i })).toBeInTheDocument()

    // Submit Bug (unified manual + file upload)
    fireEvent.click(screen.getByRole('button', { name: /^Submit Bug$/i }))
    expect(await screen.findByRole('heading', { name: /Submit a bug report/i })).toBeInTheDocument()
    expect(screen.getByText(/Upload a log or report file/i)).toBeInTheDocument()

    // Bug History & Diagnosis Details
    fireEvent.click(screen.getByRole('button', { name: /Bug History/i }))
    expect(await screen.findByRole('button', { name: /View Diagnosis/i })).toBeInTheDocument()
    const report = screen.getByRole('button', { name: /Pool exhaustion/i })
    expect(report).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText('Bug Triage Output')).toBeInTheDocument()
    expect(screen.getByText('85%')).toBeInTheDocument()
    fireEvent.click(report)
    expect(screen.queryByText('Stack Trace')).not.toBeInTheDocument()
    fireEvent.click(report)
    expect(screen.getByText('Stack Trace')).toBeInTheDocument()
    const priority = screen.getByLabelText('Filter by priority')
    fireEvent.change(priority, { target: { value: 'low' } })
    expect(screen.getByText('No bug reports match')).toBeInTheDocument()
    fireEvent.change(priority, { target: { value: 'high' } })
    fireEvent.click(screen.getByRole('button', { name: 'View in KB' }))
    expect(screen.getByDisplayValue('HIST-1')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Bug History/i }))
    fireEvent.click(screen.getByRole('button', { name: /View Diagnosis/i }))
    expect((await screen.findAllByText(/Agent 2 · Log analysis/i)).length).toBeGreaterThan(0)
    expect(screen.getByText(/Confidence 92%/i)).toBeInTheDocument()
  })

  it('opens the correction, council and knowledge pages', async () => {
    render(<App />)
    await screen.findByRole('heading', { name: /Welcome back, Alice Admin/i })
    fireEvent.click(screen.getByRole('button', { name: /Code Fix & Diff/i }))
    fireEvent.click(await screen.findByRole('button', { name: /Custom Bug Input/i }))
    expect(await screen.findByText(/complete correction cannot be reliably produced/i)).toBeInTheDocument()

    // Multi-LLM Council
    fireEvent.click(screen.getByRole('button', { name: /Multi-LLM Council/i }))
    expect(await screen.findByRole('heading', { name: /Provider setup/i })).toBeInTheDocument()

    // Historical Knowledge Base & Growth
    fireEvent.click(screen.getByRole('button', { name: /Historical Knowledge Base/i }))
    expect(await screen.findByText(/HIST-1/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Knowledge Base Growth/i }))
    expect(await screen.findByText('Indexed KB records')).toBeInTheDocument()
    expect(screen.getByText('12')).toBeInTheDocument()
  })

  it('refreshes benchmark data and keeps the last report if a later refresh fails', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Evaluation & Testing' }))
    expect(await screen.findByText('100% (15/15)')).toBeInTheDocument()
    expect(screen.getByText('Passed')).toBeInTheDocument()
    const refresh = screen.getByRole('button', { name: 'Refresh metrics' })
    global.fetch.mockImplementationOnce(() => jsonResponse({
      m2_metrics: { severity: { correct: 3, total: 4, accuracy: 0.75 } },
      m2_cases: [{ id: 'EVAL-02', language: 'Python', title: 'Pool timeout', passed: false }],
      duplicate_classification: { correct: 0, total: 2, accuracy: 0 },
      timings_ms: { log_analysis: { median: 0 }, total_ms: { median: 12.345 } },
      offline_metrics: { 'Duplicate precision': 0.925, 'Duplicate recall': null },
      submitted_bugs_analyzed: 7, submitted_bugs_total: 9, knowledge_base: { record_count: 33 },
    }))
    fireEvent.click(refresh)
    expect(refresh).toBeDisabled()
    expect(await screen.findByText('75% (3/4)')).toBeInTheDocument()
    expect(screen.getByText('0%')).toBeInTheDocument()
    expect(screen.getByText('7 / 9')).toBeInTheDocument()
    expect(screen.getByText('33 KB records indexed')).toBeInTheDocument()
    expect(screen.getByText('92.5%')).toBeInTheDocument()
    expect(screen.getByText('0.00 ms')).toBeInTheDocument()
    expect(screen.getByText('12.35 ms')).toBeInTheDocument()
    expect(screen.getByText('Mismatch')).toBeInTheDocument()
    expect(screen.queryByText('EVAL-01')).not.toBeInTheDocument()

    global.fetch.mockImplementationOnce(() => jsonResponse({ detail: 'Benchmark service unavailable' }, 503))
    fireEvent.click(refresh)
    expect(await screen.findByText('Benchmark service unavailable')).toBeInTheDocument()
    expect(screen.getByText('EVAL-02')).toBeInTheDocument()
    expect(refresh).toBeEnabled()
  })

  it('refreshes system health and distinguishes provider configuration from availability', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'System Information' }))
    expect(await screen.findByText('Connected')).toBeInTheDocument()
    expect(screen.getByText('0 of 1 providers available')).toBeInTheDocument()
    expect(screen.getByText('Not configured (.env)')).toBeInTheDocument()
    const refresh = screen.getByRole('button', { name: 'Refresh' })
    global.fetch.mockImplementationOnce(() => jsonResponse({
      database: 'SQLite', database_connected: false, smtp_configured: true,
      knowledge_base: { record_count: 2, chunk_count: 18 }, embedding_model: 'test-model',
      llm_providers: {
        ollama: { enabled: true, configured: true, available: true, model: 'test:7b' },
        gemini: { enabled: true, configured: false, available: false },
        custom: { enabled: false, configured: true, available: false },
        groq: { enabled: true, configured: true, available: false },
      },
    }))
    fireEvent.click(refresh)
    expect(refresh).toBeDisabled()
    expect(await screen.findByText('Disconnected')).toBeInTheDocument()
    expect(screen.getByText('2 records · 18 chunks')).toBeInTheDocument()
    expect(screen.getByText('test-model')).toBeInTheDocument()
    expect(screen.getByText('1 of 4 providers available')).toBeInTheDocument()
    for (const value of ['test:7b', 'Available', 'Not configured', 'Disabled', 'Unavailable']) {
      expect(screen.getByText(value)).toBeInTheDocument()
    }
    global.fetch.mockImplementationOnce(() => jsonResponse({}, 503))
    fireEvent.click(refresh)
    expect(await screen.findByText(/Could not refresh system information/)).toBeInTheDocument()
    expect(screen.getByText('test:7b')).toBeInTheDocument()
    expect(refresh).toBeEnabled()
  })

  it('saves profile and sidebar preferences and applies the language only to new bug reports', async () => {
    const user = { id: 1, username: 'alice', email: 'alice@example.com', role: 'user', is_active: true, preferences: { other: true } }
    mockAuthenticatedFetch(user)
    render(<App />)
    const settings = await screen.findByRole('button', { name: 'Settings & Account' })
    fireEvent.click(settings)
    const change = (label, value) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
    change('Full name', 'Alice Example')
    change('Theme', 'light')
    change('Default programming language', 'Go')
    fireEvent.click(screen.getByLabelText('Use this language for future tasks'))
    fireEvent.click(screen.getByLabelText('Compact bug history'))
    const preferences = { other: true, sidebar_theme: 'light', default_language: 'Go', use_default_language: true, compact_view: true }
    global.fetch.mockImplementationOnce(() => jsonResponse({ user: { ...user, full_name: 'Alice Example', preferences } }))
    fireEvent.click(screen.getByRole('button', { name: 'Save preferences' }))
    await screen.findByText('Profile and preferences saved.')
    const request = global.fetch.mock.calls.find(([path]) => path === '/api/auth/preferences')[1]
    expect(request.method).toBe('PUT')
    expect(JSON.parse(request.body)).toEqual({ full_name: 'Alice Example', preferences })
    fireEvent.click(screen.getByRole('button', { name: 'Submit Bug' }))
    expect(settings.closest('[data-sidebar-theme]')).toHaveAttribute('data-sidebar-theme', 'light')
    expect(screen.getByLabelText('Programming language')).toHaveValue('Go')
    change('Programming language', 'C++')
    fireEvent.click(settings)
    fireEvent.click(screen.getByLabelText('Use this language for future tasks'))
    global.fetch.mockImplementationOnce(() => jsonResponse({ user: { ...user, preferences: { ...preferences, use_default_language: false } } }))
    fireEvent.click(screen.getByRole('button', { name: 'Save preferences' }))
    await screen.findByText('Profile and preferences saved.')
    fireEvent.click(screen.getByRole('button', { name: 'Submit Bug' }))
    expect(screen.getByLabelText('Programming language')).toHaveValue('C++')
  })

  it('validates the password confirmation locally and clears the form after success', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Settings & Account' }))
    const update = screen.getByRole('button', { name: 'Update password' })
    const inputs = ['Current password', 'New password', 'Confirm new password'].map(label => screen.getByLabelText(label))
    const password = crypto.randomUUID()
    inputs.forEach(input => fireEvent.change(input, { target: { value: crypto.randomUUID() } }))
    fireEvent.click(update)
    expect(await screen.findByText('New passwords do not match.')).toBeInTheDocument()
    expect(global.fetch.mock.calls.some(([path]) => path === '/api/auth/change-password')).toBe(false)
    for (const input of inputs.slice(1)) fireEvent.change(input, { target: { value: password } })
    global.fetch.mockImplementationOnce(() => jsonResponse({ message: 'Updated' }))
    fireEvent.click(update)
    await screen.findByText('Password updated successfully.')
    const request = global.fetch.mock.calls.find(([path]) => path === '/api/auth/change-password')[1]
    expect(request.method).toBe('POST')
    expect(Object.keys(JSON.parse(request.body))).toEqual(['current_password', 'new_password'])
    expect(inputs.every(input => !input.value)).toBe(true)
  })

  it('opens evaluation and system pages and logs out', async () => {
    render(<App />)
    await screen.findByRole('heading', { name: /Welcome back, Alice Admin/i })
    fireEvent.click(screen.getByRole('button', { name: /Evaluation & Testing/i }))
    expect(await screen.findByText(/EVAL-01/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /System Architecture/i }))
    expect(await screen.findByText('AgentOrchestrator')).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'Core components' }).children).toHaveLength(4)
    expect(screen.getByText('SQLite + ChromaDB')).toBeInTheDocument()
    expect(screen.getAllByText(/^Agent [1-5] /)).toHaveLength(5)
    expect(screen.getByRole('heading', { level: 1, name: 'System Architecture' })).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /System Information/i }))
    expect(await screen.findByText(/all-MiniLM-L6-v2/i)).toBeInTheDocument()

    // Settings & Account + Logout returns to Login gate
    fireEvent.click(screen.getByRole('button', { name: /Settings & Account/i }))
    expect(await screen.findByRole('heading', { name: /Profile & Preferences/i })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Logout/i }))
    expect(await screen.findByRole('heading', { name: /Sign in to your workspace/i })).toBeInTheDocument()
  })
})
