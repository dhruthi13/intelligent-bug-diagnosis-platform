import React from 'react'
import { Icon } from './ui'
import './CodeFixForm.css'

const modes = [
  ['preset', 'code', 'Language Defect Presets'],
  ['submitted', 'bug', 'From Submitted Bugs'],
  ['custom', 'sliders', 'Custom Bug Input'],
]
const languages = ['Python', 'Java', 'JavaScript', 'TypeScript', 'C', 'C++', 'C#', 'SQL', 'Unknown']

function Field({ icon, label, children }) {
  return <label className="fix-field">
    <Icon name={icon} size={19} />
    <span>{label}</span>
    {children}
  </label>
}

export default function CodeFixForm({
  mode, onMode, presets, presetId, onPreset, bugs, bugId, onBug,
  form, setForm, providers, provider, onProvider, loading, onGenerate,
}) {
  function bind(name) {
    return {
      name,
      value: form[name] ?? '',
      onChange: event => {
        const value = event.target.value
        setForm(previous => ({ ...previous, [name]: value }))
      },
    }
  }

  return <div className="fix-input">
    <header className="fix-hero">
      <div className="fix-heading">
        <span><Icon name="code" size={32} /></span>
        <div>
          <small>Proposed source change</small>
          <h2>Code Fix &amp; <em>Diff</em></h2>
          <p>Generate a proposed code correction and colorized unified diff without modifying repository files.</p>
        </div>
      </div>
      <div className="fix-modes" role="group" aria-label="Source of bug">
        {modes.map(([id, icon, title]) =>
          <button type="button" key={id} aria-pressed={id === mode} onClick={() => onMode(id)}>
            <Icon name={icon} size={21} />{title}
          </button>
        )}
      </div>
    </header>
    <form className="fix-sheet" onSubmit={event => {
      event.preventDefault()
      if (!loading) onGenerate()
    }}>
      {mode === 'preset' && <Field icon="layers" label="Preset">
        <select value={presetId} onChange={e => onPreset(e.target.value)}>
          <option value="">Select a preset</option>
          {presets.map(preset => <option key={preset.id} value={preset.id}>{preset.language} — {preset.title}</option>)}
        </select>
      </Field>}
      {mode === 'submitted' && <Field icon="bug" label="Submitted bug">
        <select value={bugId} onChange={e => onBug(e.target.value)}>
          <option value="">Select a submitted bug</option>
          {bugs.map(bug => <option key={bug.bug_id} value={bug.bug_id}>{bug.bug_id} — {bug.title}</option>)}
        </select>
      </Field>}
      <div className="fix-options">
        <Field icon="tag" label="Bug title"><input {...bind('title')} /></Field>
        <Field icon="code" label="Programming language">
          <select {...bind('language')}>
            {languages.map(language => <option key={language}>{language}</option>)}
          </select>
        </Field>
        <Field icon="shield" label="Provider patch fallback">
          <select value={provider} onChange={e => onProvider(e.target.value)}>
            <option value="">No provider — deterministic preset only</option>
            {Object.entries(providers).filter(([, status]) => status.available).map(([name]) =>
              <option key={name} value={name}>{name}</option>
            )}
          </select>
        </Field>
      </div>
      <Field icon="file" label="Description"><textarea rows={4} {...bind('description')} /></Field>
      <Field icon="code" label="Original source code">
        <textarea className="fix-editor" rows={5} spellCheck={false} {...bind('original_code')}
          placeholder="Paste complete relevant source code where available..." />
      </Field>
      <div className="fix-location">
        <Field icon="alert" label="Error message"><input {...bind('error_message')} /></Field>
        <Field icon="file" label="Affected file"><input {...bind('affected_file')} /></Field>
      </div>
      {!form.original_code?.trim() && <div className="fix-notice">
        <span><Icon name="alert" size={23} /></span>
        A complete correction cannot be reliably produced until source code is supplied.
      </div>}
      <button className="fix-generate" type="submit" disabled={loading}>
        {loading ? <><span className="spinner" /> Generating…</> :
          <><Icon name="sparkles" size={20} /> Analyze and Generate Proposed Fix <Icon name="arrow" size={20} /></>}
      </button>
    </form>
  </div>
}
