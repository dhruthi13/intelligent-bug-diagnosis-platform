import React from 'react'
import { Icon } from './ui'
import './SubmitBug.css'

const details = [
  ['title', 'Bug title', 'tag', 'e.g. Login fails after password reset'],
  ['language', 'Programming language', 'code', 'e.g. Python'],
  ['project_name', 'Project or product', 'layers', 'e.g. Core Service'],
  ['component', 'Component', 'puzzle', 'e.g. Authentication'],
  ['severity', 'Reported severity', 'alert', ['Low', 'Medium', 'High', 'Critical']],
  ['priority', 'Reported priority', 'flag', ['Low', 'Medium', 'High', 'Urgent']],
  ['environment', 'Environment details', 'monitor', 'e.g. Python 3.12 · Ubuntu 24.04 · Chrome 131'],
  ['description', 'Description', 'file', 'Summarize what went wrong and the observed impact...', 3],
  ['expected_behavior', 'Expected behavior', 'target', 'What should have happened?', 3],
  ['actual_behavior', 'Actual behavior', 'bolt', 'What actually happened instead?', 3],
  ['steps_to_reproduce', 'Steps to reproduce', 'list', '1. Open login page\n2. Submit reset token...', 2],
]

const technical = [
  ['source_code', 'Relevant source code', 'code', 'Paste relevant source code snippet (optional)...', 2],
  ['error_logs', 'Error logs', 'file', 'Paste relevant application logs or error messages...', 2],
  ['stack_trace', 'Stack trace', 'layers', 'Traceback (most recent call last):\n  File "app.py", line 42, in handler...', 2],
]

function SectionTitle({ step, title, children, icon }) {
  return <header className="intake-section-title">
    <span>{step}</span>
    <div><h3>{title}</h3><p>{children}</p></div>
    <Icon name={icon} size={46} />
  </header>
}

export default function SubmitBug({ form, onChange, onSubmit, onFile, loading }) {
  function field([name, title, icon, hint, rows]) {
    const minLength = { title: 3, description: 10 }[name]
    const props = { name, value: form[name], onChange, required: Boolean(minLength), minLength }
    const wide = ['environment', 'description', 'steps_to_reproduce'].includes(name)
    return <label key={name} className={'intake-field' + (wide ? ' wide' : '')}>
      <span className="intake-icon"><Icon name={icon} size={20} /></span>
      <span>{title}{minLength && <b aria-hidden="true"> *</b>}</span>
      {Array.isArray(hint)
        ? <select {...props}>{hint.map(option => <option key={option} value={option.toLowerCase()}>{option}</option>)}</select>
        : rows
          ? <textarea {...props} rows={rows} placeholder={hint} spellCheck={technical.some(item => item[0] === name) ? false : undefined} />
          : <input {...props} placeholder={hint} />}
    </label>
  }

  return <section className="intake">
    <header className="intake-hero">
      <span>Bug intake</span>
      <h2>Submit a <em>Bug Report</em></h2>
      <p>Enter bug details manually or upload a log/report file. All five diagnostic agents run automatically on submission.</p>
    </header>
    <form onSubmit={onSubmit} aria-busy={loading}>
      <section className="intake-section">
        <SectionTitle step="01" title="Issue & reproduction details" icon="bug">
          Describe the defect, expected vs actual behavior, and environment.
        </SectionTitle>
        <div className="intake-grid">{details.map(field)}</div>
      </section>
      <section className="intake-section intake-tech">
        <SectionTitle step="02" title="Technical context & file upload" icon="code">
          Attach source snippets, error logs, stack traces, or upload a log/report file directly.
        </SectionTitle>
        <div className="intake-grid">
          {technical.map(field)}
          <label className="intake-upload"
            onDragOver={event => event.preventDefault()}
            onDrop={event => {
              event.preventDefault()
              if (!loading) onFile(event.dataTransfer.files?.[0])
            }}>
            <input type="file" disabled={loading} accept=".txt,.log,.json,.csv,.md" onChange={event => {
              onFile(event.target.files?.[0])
              event.target.value = ''
            }} />
            <span><Icon name="cloud" size={34} /></span>
            <span><strong>Upload a log or report file</strong>
              <small>Choose or drop a .txt, .log, .json, .csv or .md file (max 2 MB) to create a bug report directly.</small>
            </span>
            <span><Icon name="folder" size={20} /> Browse files</span>
          </label>
        </div>
      </section>
      <footer>
        <span><b>*</b> Required fields for manual submission</span>
        <button type="submit" disabled={loading}>
          {loading ? <><span className="spinner" /> Diagnosing…</> : <><Icon name="sparkles" size={21} /> Submit &amp; diagnose <Icon name="arrow" size={21} /></>}
        </button>
      </footer>
    </form>
  </section>
}
