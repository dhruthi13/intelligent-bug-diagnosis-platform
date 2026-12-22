import React, { useEffect, useRef, useState } from 'react'
import { EmptyState, Icon, Snippet } from './ui'
import './BugHistory.css'

export function reportFields(bug) {
  const triage = bug.triage_analysis
  return {
    severity: (bug.severity || triage?.severity || 'unknown').toLowerCase(),
    priority: (bug.priority || triage?.priority || 'unknown').toLowerCase(),
    component: bug.component || triage?.affected_component || 'Unassigned',
    status: (bug.status || 'new').toLowerCase(),
  }
}

const label = value => value.charAt(0).toUpperCase() + value.slice(1).replaceAll('_', ' ')
const percent = value => value == null ? '—' : Math.round(value * 100) + '%'
const date = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
const filters = {
  status: ['new', 'in_progress', 'resolved', 'closed'],
  severity: ['critical', 'high', 'medium', 'low'],
  priority: ['urgent', 'high', 'medium', 'low'],
}

function SymbolIcon({ name, tone = 'blue' }) {
  return <span className={'bh-symbol ' + tone}><Icon name={name} size={19} /></span>
}

function Panel({ title, icon, tone, children, action }) {
  return <section className={'bh-panel' + (action ? ' bh-evidence' : '')}>
    <SymbolIcon name={icon} tone={tone} />
    <div>
      <header><h3>{title}</h3>{action}</header>
      {children}
    </div>
  </section>
}

function Row({ title, children }) {
  return <p><b>{title}</b> {children || '—'}</p>
}

function Findings({ bug, bugs, onEvidence }) {
  const { severity, priority, component } = reportFields(bug)
  const triage = bug.triage_analysis
  const log = bug.log_analysis
  const point = log?.failure_point
  const root = bug.root_cause_analysis
  const cause = root?.root_cause_hypotheses?.[0]
  const duplicate = bug.duplicate_detection
  const evidence = root?.supporting_evidence?.[0] || duplicate?.matching_bugs?.find(match => match.source !== 'submitted')
  const fix = bug.remediation?.recommendations?.[0]
  const pattern = log?.exception_type
  const matches = pattern ? bugs.filter(item => item.log_analysis?.exception_type === pattern) : []
  const components = [...new Set(matches.map(item => reportFields(item).component))]
  const metrics = [
    ['Severity', label(severity), 'alert', severity === 'high' || severity === 'critical' ? 'red' : 'blue'],
    ['Priority', label(priority), 'flag', 'blue'],
    ['Component', component, 'box', 'violet'],
    ['Confidence Score', percent(triage?.confidence_score), 'check', 'green'],
  ]
  return <>
    <div className="bh-metrics">
      {metrics.map(([title, value, icon, tone]) => <div key={title} className={'bh-metric ' + tone}>
        <SymbolIcon name={icon} tone={tone} /><div>{title}<strong>{value}</strong></div>
      </div>)}
    </div>
    <div className="bh-columns">
      <div>
        <Panel title="Bug Triage Output" icon="bars">
          <Row title="Pipeline:">{bug.analysis_status === 'completed' && !bug.remediation ? 'Legacy · incomplete findings' : bug.analysis_status}</Row>
          {bug.agent_failures?.map((failure,i) => <p key={i}>{failure.agent} failed</p>)}
          <Row title="Severity:">{triage?.severity && label(triage.severity)}</Row>
          <Row title="Priority:">{triage?.priority && label(triage.priority)}</Row>
          <Row title="Component:">{triage?.affected_component}</Row>
          <Row title="Reasoning:">{triage?.reasoning}</Row>
        </Panel>
        <Panel title="Log Analysis Output" icon="code" tone="green">
          <Row title="Log analysis:">{log && [log.status, percent(log.confidence_score)].join(' · ')}</Row>
          <div className="bh-log">
            <Row title="Exception:">{log?.exception_type}</Row>
            <Row title="Error:">{log?.error_message}</Row>
            <Row title="Failure location:">{[point?.file_name, point?.line_number != null && 'line ' + point.line_number].filter(Boolean).join(', ')}</Row>
            <Row title="Function:">{point?.method_name}</Row>
          </div>
        </Panel>
        <Panel title="Related Bugs / Duplicate Detection" icon="copy" tone="orange">
          <Row title="Status:">{duplicate?.duplicate_status}</Row>
          <Row title="Similar bugs:">{duplicate?.matching_bugs?.map(match => match.bug_id).join(', ')}</Row>
        </Panel>
        <Panel title="Remediation Recommendation" icon="bulb" tone="green">
          <p>{fix?.recommendation_description || bug.remediation?.explanation || 'No recommendation available.'}</p>
          {fix?.implementation_guidance && <p>{fix.implementation_guidance}</p>}
          {fix?.validation_steps?.map((step,i) => <p key={i}>{step}</p>)}
          {bug.remediation && <Row title="Recommendation:">{bug.remediation.status} · {percent(bug.remediation.confidence_score)}</Row>}
          {bug.confirmed_resolution && <Row title="Confirmed resolution:">{bug.confirmed_resolution}</Row>}
          {bug.confirmed_fix_details && <><b>Confirmed fix</b><Snippet title="confirmed fix" text={bug.confirmed_fix_details} /></>}
          {bug.source_code && <><b>Submitted code</b><Snippet title="submitted code" text={bug.source_code} /></>}
        </Panel>
      </div>
      <div>
        <Panel title="Root Cause Analysis" icon="settings" tone="violet">
          <Row title={bug.confirmed_root_cause ? 'Confirmed cause:' : 'Likely cause:'}>{bug.confirmed_root_cause || cause?.hypothesis || root?.explanation}</Row>
          {root && <Row title="Assessment:">{root.status} · {percent(root.confidence_score)}</Row>}
          {!bug.confirmed_root_cause && cause?.explanation && <p>{cause.explanation}</p>}
        </Panel>
        <Panel title="Pattern Analytics" icon="bars" tone="orange">
          {pattern ? <>
            <Row title="Exception pattern:">{pattern}</Row>
            <Row title="Affected components:">{components.join(', ')}</Row>
            <Row title="Frequency:">{matches.length} of {bugs.length} reports</Row>
          </> : <p>No exception pattern recorded.</p>}
        </Panel>
        <Panel title="Retrieved Historical Evidence" icon="database" tone="green"
          action={evidence?.bug_id && <button type="button" onClick={() => onEvidence(evidence.bug_id)}>View in KB <Icon name="arrow" size={15} /></button>}>
          {evidence ? <>
            <span className="bh-score">Similarity<strong>{percent(evidence.similarity_score)}</strong></span>
            <Row title="Similar bug:">{evidence.bug_id}</Row>
            <Row title="Summary:">{evidence.title || evidence.summary}</Row>
            <Row title="Resolution:">{evidence.resolution || evidence.historical_resolution}</Row>
          </> : <p>No historical match retrieved.</p>}
        </Panel>
        <Panel title="Stack Trace" icon="layers">
          {bug.stack_trace ? <Snippet text={bug.stack_trace} title="stack trace" /> : <p>No stack trace submitted.</p>}
        </Panel>
      </div>
    </div>
  </>
}

export default function BugHistory({ reports, bugs, initialReportId, compact, filter, onFilter, onDelete, onEvidence, navigate, children }) {
  const [selected, setSelected] = useState(initialReportId)
  const target = useRef(null)
  const active = reports.some(bug => bug.bug_id === selected)
    ? selected
    : compact || selected === null ? null : reports[0]?.bug_id

  useEffect(() => {
    if (!initialReportId) return
    target.current?.focus({ preventScroll: true })
    target.current?.scrollIntoView?.({ block: 'start', behavior: 'instant' })
  }, [initialReportId])

  return <section className="bh">
    <header className="bh-header">
      <SymbolIcon name="history" tone="violet" />
      <div><h2>Bug History</h2><p>View detailed history of all submitted bug reports</p></div>
      <button type="button" className="button button-outline button-sm" onClick={() => navigate('submit')}><Icon name="plus" size={15} /> New report</button>
    </header>
    <div className="bh-tools">
      <label><Icon name="search" size={17} /><input aria-label="Search bugs" placeholder="Search by title, component or ID..." value={filter.text} onChange={e => onFilter('text', e.target.value)} /></label>
      {Object.entries(filters).map(([key, values]) => <select key={key} aria-label={'Filter by ' + key} value={filter[key]} onChange={e => onFilter(key, e.target.value)}>
        <option value="">All {label(key)}</option>
        {[...new Set([...values, ...bugs.map(bug => reportFields(bug)[key])])].map(value => <option key={value} value={value}>{label(value)}</option>)}
      </select>)}
      <select aria-label="Sort bugs" value={filter.sort} onChange={e => onFilter('sort', e.target.value)}>
        <option value="newest">Sort by: Date ↓</option><option value="oldest">Sort by: Date ↑</option><option value="severity">Highest severity</option>
      </select>
    </div>
    {!reports.length && <EmptyState icon="inbox" title="No bug reports match" description="Try adjusting your filters or submit a new report." />}
    {reports.map(bug => {
      const open = active === bug.bug_id
      const { severity, status, component } = reportFields(bug)
      return <article key={bug.bug_id}>
        <button className="bh-toggle" type="button" aria-expanded={open}
          ref={initialReportId === bug.bug_id ? target : null}
          onClick={() => setSelected(open ? null : bug.bug_id)}>
          <SymbolIcon name="bug" />
          <span><strong>{bug.title}</strong>
            <small>Submitted on: {bug.created_at ? date.format(new Date(bug.created_at)) : '—'} · Component: {component} · Language: {bug.language || '—'}</small>
          </span>
          <span className={'severity-badge severity-' + severity}><Icon name="alert" size={13} />{label(severity)}</span>
          <Icon name="chevron" size={18} />
        </button>
        {open && <Findings bug={bug} bugs={bugs} onEvidence={onEvidence} />}
        <footer>
          <span>{bug.bug_id} · {label(status)}{bug.project_name && ' · ' + bug.project_name}</span>
          <button type="button" onClick={() => navigate('bug-detail', bug.bug_id)}>View Diagnosis <Icon name="arrow" size={14} /></button>
          <button type="button" aria-label={'Delete ' + bug.bug_id} onClick={() => onDelete(bug)}><Icon name="trash" size={15} /></button>
        </footer>
      </article>
    })}
    {children}
  </section>
}
