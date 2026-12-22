import React, { useState } from 'react'
import { EmptyState, Icon, Pagination } from './ui'
import './KnowledgeGrowth.css'

export function GrowthHeader({ onRefresh, loading }) {
  return (
    <div className="growth-heading">
      <div className="breadcrumb"><span>Workspace</span><span>/</span><strong>Knowledge Base Growth</strong></div>
      <div className="growth-title">
        <span className="growth-icon"><Icon name="growth" size={28} /></span>
        <div>
          <h1>Knowledge Base Growth</h1>
          <p>Only resolved, reviewed and approved records can be indexed into the trusted historical collection.</p>
        </div>
        <button type="button" className="button button-outline" onClick={onRefresh} disabled={loading}>
          <Icon name="refresh" size={17} /> Refresh status
        </button>
      </div>
    </div>
  )
}

function Metric({ icon, tone, caption, label, value, detail }) {
  return (
    <article className={`growth-metric ${tone}`}>
      <span className="growth-icon"><Icon name={icon} size={32} /></span>
      <div>
        <span className="growth-caption">{caption}</span>
        <h2>{label}</h2>
        <strong>{value}</strong>
        <small>{detail}</small>
      </div>
    </article>
  )
}

export function GrowthMetrics({ stats, resolved, submitted }) {
  const approved = resolved.filter(bug => bug.kb_approved).length
  const indexed = resolved.filter(bug => bug.kb_indexed).length
  return (
    <div className="growth-metrics">
      <Metric icon="layers" tone="violet" caption="Collection" label="Indexed KB records"
        value={stats.record_count || 0} detail={stats.collection_name || 'Historical defects'} />
      <Metric icon="database" tone="blue" caption="Embeddings" label="Indexed vector chunks"
        value={stats.chunk_count || 0} detail="Chunked records stored in ChromaDB" />
      <Metric icon="check" tone="green" caption="Approval pipeline" label="Resolved & indexed bugs"
        value={`${indexed} / ${resolved.length}`} detail={`${approved} approved · ${submitted} submitted`} />
    </div>
  )
}

export function ApprovalRules({ stats }) {
  return (
    <aside className="growth-rules growth-panel">
      <div className="growth-section-title">
        <span className="growth-icon"><Icon name="verified" size={28} /></span>
        <div><h2>Approval rules</h2><span>Knowledge quality gate</span></div>
      </div>
      <ul>
        <li>Bug must be resolved or closed.</li>
        <li>Confirmed resolution is required.</li>
        <li>Agent recommendations are not treated as confirmed fixes.</li>
        <li>Approved records are indexed by chunk and embedding.</li>
      </ul>
      <div className="growth-collection">
        <strong>Collection</strong>
        <span>{stats.collection_name || 'historical_bug_reports'}</span>
      </div>
      <div className="growth-storage"><span className="live-dot" />{stats.record_count || 0} records · {stats.chunk_count || 0} chunks</div>
    </aside>
  )
}

const pageSize = 8

export function GrowthQueue({ bugs, selectedId, onSelect }) {
  const [page, setPage] = useState(1)
  const totalPages = Math.max(1, Math.ceil(bugs.length / pageSize))
  const current = Math.min(page, totalPages)
  const rows = bugs.slice((current - 1) * pageSize, current * pageSize)

  return (
    <section className="growth-queue growth-panel" aria-label="Resolved bugs in growth queue">
      <div className="growth-section-title">
        <span className="growth-icon"><Icon name="layers" size={22} /></span>
        <h2>Resolved bugs in growth queue</h2>
        <span className="growth-total"><strong>{bugs.length}</strong> resolved</span>
      </div>
      {rows.length ? rows.map(bug => (
        <button type="button" className="growth-row" key={bug.bug_id}
          aria-pressed={selectedId === bug.bug_id} onClick={() => onSelect(bug.bug_id)}
          title={`${bug.component || 'Unknown component'} · ${bug.resolution_status || bug.status}`}>
          <span className="growth-report">
            <b>{bug.bug_id}</b><span>{bug.title}</span>
          </span>
          <span className={bug.kb_approved ? 'growth-state approved' : 'growth-state pending'}>
            <Icon name={bug.kb_approved ? 'check' : 'clock'} size={14} />
            {bug.kb_approved ? 'Approved' : 'Pending approval'}
          </span>
          <span className={bug.kb_indexing_error && !bug.kb_indexed ? 'growth-failed' : ''}>
            {bug.kb_indexed ? 'Indexed in KB' : bug.kb_indexing_error ? 'Indexing failed' : 'Not indexed'}
          </span>
        </button>
      )) : <EmptyState compact icon="database" description="No resolved bugs yet. Select a submitted bug above and mark it resolved first." />}
      <Pagination page={current} totalPages={totalPages} totalItems={bugs.length} onPageChange={setPage} />
    </section>
  )
}
