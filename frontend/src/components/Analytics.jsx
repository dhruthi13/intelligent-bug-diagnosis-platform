import React, { useState } from 'react'
import { Callout, EmptyState, Icon } from './ui'
import './Analytics.css'

export const defaultFilters = { period: '', language: '', severity: '', priority: '', component: '', exception_type: '', date_from: '', date_to: '' }

export function analyticsQuery(filters) {
  const { period, ...query } = filters
  if (Number(period)) {
    const today = new Date()
    query.date_to = today.toISOString().slice(0, 10)
    today.setUTCDate(today.getUTCDate() - Number(period) + 1)
    query.date_from = today.toISOString().slice(0, 10)
  }
  return new URLSearchParams(Object.entries(query).filter(([, value]) => value))
}

function Panel({ icon, title, children }) {
  return <section className="da-panel">
    <h3><Icon name={icon} size={21} />{title}</h3>
    <div className="da-body">{children}</div>
  </section>
}

function Distribution({ title, icon, data }) {
  const entries = Object.entries(data || {}).sort((a, b) => b[1] - a[1])
  const max = entries[0]?.[1] || 1
  return <Panel title={title} icon={icon}>
    {entries.length ? <div className="da-bars">{entries.map(([label, count]) =>
      <div key={label} className="da-row">
        <span title={label}>{label}</span>
        <div className="da-track"><i style={{ width: (count / max * 100) + '%' }} /></div>
        <b>{count}</b>
      </div>)}</div> : <p>No data recorded.</p>}
  </Panel>
}

function Filters({ data, filters, setFilters, load, loading }) {
  const [extra, setExtra] = useState(Boolean(filters.component || filters.exception_type))
  const update = key => event => {
    const value = event.target.value
    setFilters(previous => ({ ...previous, [key]: value, ...(key === 'period' ? { date_from: '', date_to: '' } : {}) }))
  }
  const select = (key, title, icon, all, values) => <label>
    <span><Icon name={icon} />{title}</span>
    <select value={filters[key]} onChange={update(key)}>
      <option value="">{all}</option>
      {values.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
    </select>
  </label>
  const languages = [...new Set([...(data?.languages || []), filters.language].filter(Boolean))]
  return <form className="da-filter" onSubmit={e => { e.preventDefault(); load() }}>
    {select('period', 'Evaluation period', 'calendar', 'All time', [['7','Last 7 days'], ['30','Last 30 days'], ['90','Last 90 days'], ['custom','Custom dates']])}
    {select('language', 'Language', 'code', 'All languages', languages.map(name => [name, name]))}
    {select('severity', 'Severity', 'layers', 'All severities', [['critical','Critical'],['high','High'],['medium','Medium'],['low','Low'],['info','Info']])}
    {select('priority', 'Priority', 'flag', 'All priorities', [['urgent','Urgent'],['high','High'],['medium','Medium'],['low','Low'],['info','Info']])}
    <div className="da-actions">
      <button disabled={loading} className="button button-primary">{loading ? 'Loading…' : 'Apply Filters'}</button>
      <button disabled={loading} className="button button-outline" type="button" onClick={() => { setFilters(defaultFilters); setExtra(false); load(defaultFilters) }}>Reset</button>
      <button type="button" aria-expanded={extra} aria-label="Component and exception filters" title="Component and exception filters" className="da-extra" onClick={() => setExtra(!extra)}><Icon name="sliders" /></button>
    </div>
    {(extra || filters.period === 'custom') && <div className="da-secondary">
      {filters.period === 'custom' && <>
        <label>From date<input type="date" value={filters.date_from} onChange={update('date_from')} /></label>
        <label>To date<input type="date" value={filters.date_to} onChange={update('date_to')} /></label>
      </>}
      {extra && <>
        <label>Component<input value={filters.component} onChange={update('component')} /></label>
        <label>Exception<input value={filters.exception_type} onChange={update('exception_type')} /></label>
      </>}
    </div>}
  </form>
}

export default function Analytics({ data, ...props }) {
  const roots = Object.entries(data?.root_cause_hypotheses || {})
  const kb = data?.historical_summary
  return <div className="da">
    <Filters data={data} {...props} />
    {data?.invalid_filter ? <Callout tone="error">{data.invalid_filter}</Callout> : !data || data.insufficient_data ?
      <EmptyState icon="activity" title={data ? 'No matching bug records' : 'Analytics unavailable'} description={data ? 'Change the filters or submit bug reports first.' : 'The backend statistics could not be loaded.'} /> :
      <>
        <div className="da-metrics">
          {[
            ['code', 'Total defects', data.total_bugs],
            ['alert', 'Critical defects', data.severity?.critical || 0],
            ['layers', 'Unique patterns', data.unique_patterns ?? Object.keys(data.error_patterns || {}).length],
          ].map(([icon, label, count]) => <article key={label} title={icon === 'layers' ? 'Distinct normalized error messages' : undefined}>
            <Icon name={icon} size={36} /><div>{label}<strong>{count}</strong></div>
          </article>)}
        </div>
        <div className="da-grid">
          <Distribution icon="shield" title="Severity" data={data.severity} />
          <Distribution icon="flag" title="Priority" data={data.priority} />
          <Distribution icon="grid" title="Categories" data={data.categories} />
          <Distribution icon="layers" title="Exceptions" data={data.exceptions} />
          <Distribution icon="copy" title="Duplicate requests" data={data.duplicate_statuses} />
          <Distribution icon="activity" title="Error patterns" data={data.error_patterns} />
        </div>
        <div className="da-bottom">
          <Distribution icon="target" title="Reproduction patterns" data={data.reproduction_patterns} />
          <div className="da-stack">
            <Panel icon="bulb" title="Recurring root-cause hypotheses">
              {roots.length ? <ul>{roots.map(([name, count]) => <li key={name}>{name} <b>({count})</b></li>)}</ul> : <p>No recurring evidence was found.</p>}
            </Panel>
            <Panel icon="bars" title="Time trend">
              {data.trend?.length ? <div className="da-trend">{[...data.trend].reverse().map(item => <p key={item.date}>{item.date} <b>{item.count}</b></p>)}</div> : <p>No dated records.</p>}
            </Panel>
            <div className="da-grid">
              <Panel icon="link" title="Duplication & related clusters">
                {data.duplicate_clusters?.length ? <ul>{data.duplicate_clusters.map(c => <li key={c.anchor_bug_id}>{c.match_count} matches for {c.anchor_title} ({c.anchor_bug_id}) · top {Math.round((c.top_similarity || 0) * 100)}%</li>)}</ul> : <p>No recurring duplicate clusters detected.</p>}
              </Panel>
              <Panel icon="book" title="Historical knowledge base">
                {kb ? <><p><b>{kb.record_count || 0}</b> unique historical records</p><p><b>{kb.chunk_count || 0}</b> indexed vector chunks in {kb.collection_name}</p></> : <p>Historical summary unavailable.</p>}
              </Panel>
            </div>
          </div>
        </div>
        <details open><summary>Components ({Object.keys(data.components || {}).length}), exception types ({Object.keys(data.exceptions || {}).length}) and remediation</summary>
          <div className="da-grid">
            <Distribution icon="box" title="Components" data={data.components} />
            <Distribution icon="bulb" title="Remediation patterns (proposed)" data={data.remediation_patterns} />
            <Distribution icon="check" title="Confirmed resolutions" data={data.confirmed_resolutions} />
          </div>
        </details>
      </>}
  </div>
}
