import React from 'react'
import { EmptyState, Icon, Pagination } from './ui'
import './KnowledgeBase.css'

function CollectionSummary({ stats }) {
  return (
    <aside className="kb-summary" aria-label="Local vector collection">
      <div className="kb-summary-heading">
        <span className="kb-icon"><Icon name="database" size={24} /></span>
        <div><strong>Knowledge base</strong><small>Local vector collection</small></div>
        <svg className="kb-watermark" viewBox="0 0 24 24" aria-hidden="true">
          <ellipse cx="12" cy="5" rx="11" ry="3.6" />
          {[5, 11, 17].map(y => <path key={y} d={`M1 ${y}a11 3.6 0 0 0 22 0v6a11 3.6 0 0 1-22 0Z`} />)}
        </svg>
      </div>
      <dl>
        <div><dt>Indexed records</dt><dd className="kb-count">{stats.record_count || 0}</dd></div>
        <div><dt>Vector chunks</dt><dd>{stats.chunk_count || 0} chunks</dd></div>
        <div><dt>Collection</dt><dd>{stats.collection_name || 'historical_bug_reports'}</dd></div>
      </dl>
      <div className="kb-storage"><span className="live-dot" />Stored locally with ChromaDB</div>
    </aside>
  )
}

function RecordTable({ records, onInspect }) {
  return (
    <div className="kb-results">
      <table aria-label="Historical defects">
        <thead>
          <tr>
            <th scope="col">Bug ID</th>
            <th scope="col">Summary</th>
            <th scope="col">Component</th>
            <th scope="col">Severity</th>
            <th scope="col">Source</th>
            <th scope="col">Resolution</th>
            <th scope="col" aria-label="Actions" />
          </tr>
        </thead>
        <tbody>
          {records.map(record => (
            <tr key={`${record.collection}-${record.bug_id}`}>
              <td title={record.bug_id}>{record.bug_id}</td>
              <td title={record.title}>{record.title}</td>
              <td title={record.component}>{record.component || '—'}</td>
              <td>
                <span className={`severity-badge severity-${(record.severity || 'unknown').toLowerCase()}`}>
                  {record.severity || 'Unknown'}
                </span>
              </td>
              <td title={record.source}>{record.source || '—'}</td>
              <td title={record.resolution}>{record.resolution || '—'}</td>
              <td><button type="button" className="text-button" onClick={() => onInspect(record)}>Inspect</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function KnowledgeBase({
  stats, file, onSelectFile, onImport, loading,
  filter, setFilter, results, page, pageSize, onPageChange, onInspect,
}) {
  const total = results.total || 0
  const update = key => event => {
    const value = event.target.value
    setFilter(previous => ({ ...previous, [key]: value }))
  }

  return (
    <div className="kb-content">
      <section className="kb-import kb-panel" aria-label="Dataset import">
        <label className="kb-picker">
          <input type="file" accept=".csv,.json" aria-label="Choose a dataset to import"
            onChange={event => {
              onSelectFile(event.target.files?.[0] || null)
              event.target.value = ''
            }} />
          <span className="kb-icon"><Icon name="upload" size={29} /></span>
          <strong>{file ? file.name : 'Choose a dataset to import'}</strong>
          <span>{file ? `${(file.size / 1024).toFixed(1)} KB · Ready to import` : 'Select a CSV or JSON file from your device'}</span>
          <span className="button button-outline">{file ? 'Change file' : 'Browse files'}</span>
          <small>Supported formats: CSV and JSON</small>
        </label>
        <CollectionSummary stats={stats} />
        <div className="kb-import-actions">
          <button type="button" className="button button-primary" onClick={onImport} disabled={loading || !file}>
            {loading ? <><span className="spinner" /> Importing…</> : <>Import dataset <Icon name="arrow" size={18} /></>}
          </button>
          <span>Records are cleaned, chunked, embedded, and indexed in ChromaDB.</span>
        </div>
      </section>

      <section className="kb-browse kb-panel">
        <div className="kb-browse-heading">
          <span className="kb-icon"><Icon name="layers" size={24} /></span>
          <h2>Browse historical defects</h2>
          <span className="kb-total" aria-live="polite">{total} {total === 1 ? 'record' : 'records'}</span>
        </div>
        <form className="kb-filters" onSubmit={event => { event.preventDefault(); onPageChange(1) }}>
          <label>
            <Icon name="search" size={18} />
            <input aria-label="Filter by keyword, bug ID, or resolution" placeholder="Filter by keyword, bug ID, or resolution"
              value={filter.q} onChange={update('q')} />
          </label>
          <input aria-label="Component" placeholder="Component" value={filter.component} onChange={update('component')} />
          <input aria-label="Source" placeholder="Source (e.g., synthetic, mozilla)" value={filter.source} onChange={update('source')} />
          <button type="submit" className="button button-primary">Filter</button>
        </form>
        {results.records?.length
          ? <RecordTable records={results.records} onInspect={onInspect} />
          : <EmptyState compact icon="database" title="No historical records match" description="Import a CSV/JSON dataset or clear the filter criteria." />}
        <Pagination page={page} totalPages={Math.ceil(total / pageSize)} totalItems={total} onPageChange={onPageChange} />
      </section>
    </div>
  )
}
