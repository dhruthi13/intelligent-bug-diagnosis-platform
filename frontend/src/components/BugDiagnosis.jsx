import React, { useEffect, useRef, useState } from 'react'
import { Callout, Icon, Snippet } from './ui'
import './BugDiagnosis.css'

const percent = value => value == null ? '—' : Math.round(value * 100) + '%'
const sections = [
  ['summary', 'Summary'], ['diagnosis', 'Diagnosis'], ['agents', 'Agent Views'],
  ['history', 'Historical Evidence'], ['resolution', 'Resolution'], ['context', 'Code & Files'],
]

function Heading({ icon, children, level: Title = 'h3' }) {
  return <div className="bd-heading">
    <span className="bd-icon"><Icon name={icon} /></span>
    <Title>{children}</Title>
  </div>
}

function Status({ value, children }) {
  return <span className={'bd-status bd-' + value}>{children || value?.replaceAll('_', ' ')}</span>
}

function Assessment({ analysis }) {
  return <div className="bd-tags">
    <Status value={analysis.status || 'completed'} />
    <span>Confidence {percent(analysis.confidence_score)}</span>
  </div>
}

function References({ label, ids }) {
  return ids?.length > 0 && <div className="bd-tags">{label}{ids.map(id => <code key={id}>{id}</code>)}</div>
}

function Summary({ bug }) {
  const triage = bug.triage_analysis
  const cause = bug.root_cause_analysis?.root_cause_hypotheses?.[0]
  const steps = bug.steps_to_reproduce?.split(/\r?\n/).filter(line => line.trim())
  const facts = [
    ['Severity', bug.severity], ['Priority', bug.priority], ['Language', bug.language || 'Unknown'],
    ['Status', bug.status], ['Reported component', triage?.reported_component],
    ['Reported severity', triage?.reported_severity], ['Reported priority', triage?.reported_priority],
    ['Environment', bug.environment],
  ]
  const context = [
    ['Submitted context', 'code', bug.source_code, bug.language ? 'Submitted source · ' + bug.language : 'Submitted source'],
    ['Error logs', 'alert', bug.error_logs],
    ['Stack trace', 'layers', bug.stack_trace],
  ].filter(([, , text]) => text)

  return <section className="bd-panel" id="bd-summary" tabIndex={-1}>
    <Heading icon="file">Bug summary</Heading>
    <p className="bd-description">{bug.description}</p>
    <div className="bd-meta">{facts.map(([name, value]) => value &&
      <span key={name}>{name} <b>{value}</b></span>)}</div>
    <div className="bd-grid">
      {bug.actual_behavior && <div className="bd-card">
        <Heading level="h4" icon="alert">Observed behavior</Heading>
        <p>{bug.actual_behavior}</p>
      </div>}
      {(bug.confirmed_root_cause || cause?.hypothesis) && <div className="bd-card">
        <Heading level="h4" icon="target">{bug.confirmed_root_cause ? 'Confirmed cause' : 'Likely root cause'}</Heading>
        <p>{bug.confirmed_root_cause || cause.hypothesis}</p>
      </div>}
      {bug.expected_behavior && <div className="bd-card bd-wide">
        <Heading level="h4" icon="check">Expected behavior</Heading>
        <p>{bug.expected_behavior}</p>
      </div>}
      {steps?.length > 0 && <div className="bd-card bd-wide">
        <Heading level="h4" icon="list">Steps to reproduce</Heading>
        <ol>{steps.map((step, i) => <li key={i}>{step.replace(/^\s*\d+[.)]\s+/, '')}</li>)}</ol>
      </div>}
    </div>
    <div id="bd-context" tabIndex={-1}>
      {context.length ? context.map(([title, icon, text, caption]) => <div className="bd-code" key={title}>
        <Heading level="h4" icon={icon}>{title}</Heading>
        <Snippet title={caption ? 'submitted source' : title.toLowerCase()} text={text} caption={caption} />
      </div>) : <p>No source code, logs or stack trace submitted.</p>}
    </div>
  </section>
}

function Diagnosis({ bug }) {
  const { triage_analysis: triage, log_analysis: log, root_cause_analysis: root,
    duplicate_detection: duplicate, remediation: fix } = bug
  const point = log?.failure_point
  const location = [point?.file_name, point?.class_name, point?.method_name,
    point?.line_number != null && 'line ' + point.line_number].filter(Boolean).join(' · ')

  return <section className="bd-panel" id="bd-diagnosis" tabIndex={-1}>
    <Heading icon="pipeline">A. 5-Agent Diagnosis
      <Status value={bug.analysis_status || 'pending'}>
        {bug.analysis_status === 'completed' && !fix && 'Legacy · incomplete findings'}
      </Status>
    </Heading>
    {bug.agent_failures?.length > 0 && <Callout tone="error"><b>Agent failures</b>
      {bug.agent_failures.map((failure, i) => <p key={i}>{failure.agent} · {failure.error}</p>)}
    </Callout>}
    <div className="bd-grid">
      <section className="bd-card">
        <Heading level="h4" icon="search">Agent 1 · Triage analysis</Heading>
        {triage ? <>
          <dl className="bd-facts">
            <div><dt>Severity</dt><dd>{triage.severity}</dd></div>
            <div><dt>Priority</dt><dd>{triage.priority}</dd></div>
            <div><dt>Component</dt><dd>{triage.affected_component}</dd></div>
            <div><dt>Confidence</dt><dd>{percent(triage.confidence_score)}</dd></div>
          </dl>
          <p>{triage.reasoning || 'No reasoning available.'}</p>
        </> : <p>Triage analysis is not available for this report.</p>}
      </section>
      <section className="bd-card">
        <Heading level="h4" icon="file">Agent 2 · Log analysis</Heading>
        {log ? <>
          <Assessment analysis={log} />
          <p><b>Exception</b> {log.exception_type || 'Not detected'}</p>
          <p><b>Error message</b> {log.error_message || 'Not detected'}</p>
          <p><b>Failure point</b> {location || 'Not detected'}</p>
          <p><b>Affected code path</b> {log.affected_code_path?.join(' → ') || 'Not detected'}</p>
          {log.notes && <p>{log.notes}</p>}
        </> : <p>Log analysis is not available for this report.</p>}
      </section>
      <section className="bd-card">
        <Heading level="h4" icon="target">Agent 3 · Root cause analysis</Heading>
        {root ? <>
          <Assessment analysis={root} />
          <p>{root.explanation}</p>
          {root.root_cause_hypotheses?.map((item, i) => <article className="bd-item" key={i}>
            <strong>{item.hypothesis}</strong>
            <p>{item.explanation}</p>
            <small>Hypothesis confidence: {percent(item.confidence_score)}</small>
          </article>)}
        </> : <p>Root cause analysis is not available.</p>}
      </section>
      <section className="bd-card">
        <Heading level="h4" icon="layers">Agent 4 · Duplicate detection</Heading>
        {duplicate ? <>
          <div className="bd-tags">
            <Status value={duplicate.is_duplicate ? 'completed' : 'partial'}>{duplicate.duplicate_status}</Status>
            <span>{percent(duplicate.similarity_score)} top match</span>
          </div>
          <p>{duplicate.explanation}</p>
          {duplicate.matching_bugs?.length ? duplicate.matching_bugs.map(item =>
            <article className="bd-item" key={item.bug_id}>
              <strong>{item.bug_id} · {item.title} · {percent(item.similarity_score)}</strong>
              {item.description && <p>{item.description}</p>}
              {item.historical_root_cause && <p><b>Historical cause</b> {item.historical_root_cause}</p>}
              {item.historical_resolution && <p><b>Resolution</b> {item.historical_resolution}</p>}
            </article>) : <p>No significant historical or submitted duplicate match was found.</p>}
        </> : <p>Duplicate detection is not available.</p>}
      </section>
      <section className="bd-card bd-wide" id="bd-resolution" tabIndex={-1}>
        <Heading level="h4" icon="bulb">Agent 5 · Remediation recommendations</Heading>
        {bug.confirmed_resolution && <p><b>Confirmed resolution</b> {bug.confirmed_resolution}</p>}
        {bug.confirmed_fix_details && <><b>Confirmed fix</b><Snippet text={bug.confirmed_fix_details} title="confirmed fix" /></>}
        {fix ? <>
          <Assessment analysis={fix} />
          {fix.explanation && <p>{fix.explanation}</p>}
          {fix.recommendations?.length ? fix.recommendations.map((item, i) =>
            <article className="bd-item" key={i}>
              <span className="bd-badge">{(item.evidence_type || 'agent_generated_reasoning').replaceAll('_', ' ')}</span>
              <strong>{item.recommendation_description}</strong>
              <p><b>Implementation</b> {item.implementation_guidance}</p>
              <References label="Supports" ids={item.supporting_historical_bugs} />
              {item.validation_steps?.length > 0 && <><b>Validation</b><ul>{item.validation_steps.map((step, j) => <li key={j}>{step}</li>)}</ul></>}
              <small>Recommendation confidence: {percent(item.confidence_score)}</small>
            </article>) : <p>No remediation recommendation is available.</p>}
        </> : <p>Remediation analysis is not available.</p>}
      </section>
    </div>
  </section>
}

function Evidence({ bug, jump }) {
  const root = bug.root_cause_analysis
  const evidence = root?.supporting_evidence || []
  const reasoning = root?.reasoning?.agent_generated_reasoning
  const hypothesis = root?.root_cause_hypotheses?.[0]?.hypothesis
  return <>
    <section className="bd-panel" id="bd-history" tabIndex={-1}>
      <Heading icon="database">Related historical evidence</Heading>
      {evidence.length ? evidence.map((item, i) => <div className="bd-row" key={i}>
        <strong>{item.bug_id}</strong><span>{item.title}</span>
        <button type="button" aria-label={'View evidence for ' + item.bug_id}
          onClick={() => jump('agents', 'bd-evidence-' + i)}>View</button>
      </div>) : <p>No historical evidence retrieved.</p>}
    </section>
    <section className="bd-panel" id="bd-agents" tabIndex={-1}>
      <Heading icon="target">B. Root cause analysis
        {bug.confirmed_root_cause && <Status value="completed">Confirmed</Status>}
      </Heading>
      {bug.confirmed_root_cause || hypothesis
        ? <p><b>{bug.confirmed_root_cause ? 'Confirmed cause' : 'Leading hypothesis'}</b> {bug.confirmed_root_cause || hypothesis}</p>
        : <p>Insufficient evidence for a root-cause hypothesis.</p>}
      {reasoning?.length > 0 && <><b>Agent-generated reasoning</b><ul>{reasoning.map((line, i) => <li key={i}>{line}</li>)}</ul></>}
      <References label="Historical references" ids={root?.historical_bug_ids} />
      {evidence.map((item, i) => <article className="bd-card" key={i} id={'bd-evidence-' + i} tabIndex={-1}>
        <span className="bd-badge">Similarity {percent(item.similarity_score)}</span>
        <Heading level="h4" icon="file">{item.bug_id} — {item.title}</Heading>
        {item.description && <p>{item.description}</p>}
        {item.source && <p><b>Source</b> {item.source}</p>}
        {item.confirmed_root_cause && <p><b>Historical cause</b> {item.confirmed_root_cause}</p>}
        {item.resolution && <p><b>Resolution</b> {item.resolution}</p>}
      </article>)}
    </section>
  </>
}

export default function BugDiagnosis({ bug, submitted, loading, onBack, onRetry, onCodeFix }) {
  const [active, setActive] = useState('summary')
  const header = useRef(null)
  useEffect(() => {
    header.current?.focus({ preventScroll: true })
    header.current?.scrollIntoView?.({ block: 'start', behavior: 'instant' })
  }, [])

  function jump(section, id = 'bd-' + section) {
    setActive(section)
    const target = document.getElementById(id)
    target?.focus({ preventScroll: true })
    target?.scrollIntoView?.({ block: 'start', behavior: 'instant' })
  }

  return <div className="bd">
    <header className="bd-header" ref={header} tabIndex={-1}>
      <span className="bd-icon"><Icon name="bug" size={31} /></span>
      <div>
        <h2>{bug.title}</h2>
        <p>{bug.bug_id} · {bug.project_name || 'Workspace'} · {bug.component || 'General'} · Submitted {submitted}</p>
      </div>
      <div className="bd-actions">
        <button type="button" className="button button-outline" onClick={onBack}><Icon name="back" size={15} /> Back</button>
        <button type="button" className="button button-outline" onClick={onRetry} disabled={loading}><Icon name="refresh" size={16} /> Retry Analysis</button>
        <button type="button" className="button button-primary" onClick={onCodeFix}>Open Code Fix <Icon name="external" size={15} /></button>
      </div>
    </header>
    <nav aria-label="Diagnosis sections">
      {sections.map(([id, label]) => <button key={id} type="button" aria-controls={'bd-' + id}
        aria-current={active === id ? 'location' : undefined} onClick={() => jump(id)}>{label}</button>)}
    </nav>
    <Summary bug={bug} />
    <Diagnosis bug={bug} />
    <Evidence bug={bug} jump={jump} />
  </div>
}
