import React, { useState } from 'react'

export function Icon({ name, size = 18, className = '' }) {
  const paths = {
    message: <path d="M3 4h18v13h-6l-3 4-3-4H3Z" />,
    checkSquare: <><rect x="3" y="3" width="18" height="18" rx="4" /><path d="m7.5 12 3 3 6-6" /></>,
    lock: <><rect x="4" y="10" width="16" height="12" rx="2.5" /><path d="M7 10V7a5 5 0 0 1 10 0v3" /></>,
    sun: <><circle cx="12" cy="12" r="4.5" /><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" /></>,
    logout: <path d="M13 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h8m-3-9h12m-5-5 5 5-5 5" />,
    pencil: <path d="m4 15 12-12 5 5-12 12-6 1zM13 6l5 5" />,
    info: <><circle cx="12" cy="12" r="9" /><path d="M12 11v6" /><circle cx="12" cy="7.5" r=".6" fill="currentColor" /></>,
    share: <><circle cx="5" cy="12" r="3" /><circle cx="18" cy="5" r="3" /><circle cx="18" cy="19" r="3" /><path d="m8 10.5 7-4m-7 7 7 4" /></>,
    gear: <><circle cx="12" cy="12" r="3.3" /><path d="M10 2h4l.7 2.8 1.6.7 2.5-1.4 2.1 2.2-1.4 2.5.7 1.6 2.8.6v3l-2.8.6-.7 1.6 1.4 2.5-2.1 2.2-2.5-1.4-1.6.7L14 23h-4l-.7-2.8-1.6-.7-2.5 1.4-2.1-2.2 1.4-2.5-.7-1.6L1 14v-3l2.8-.6.7-1.6-1.4-2.5 2.1-2.2 2.5 1.4 1.6-.7Z" /></>,
    external: <path d="M14 4h6v6m0-6L10 14m0-9H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5" />,
    play: <path d="M6 3v18l14-9Z" />,
    profile: <><circle cx="12" cy="7" r="5" /><path d="M3 22c0-5 4-7 9-7s9 2 9 7" /></>,
    people: <><circle cx="10" cy="8" r="4" /><path d="M2 21v-2a6 6 0 0 1 6-5h4a6 6 0 0 1 6 5v2ZM17 5a3.5 3.5 0 0 1 0 7m2 3q4 1 3 6" /></>,
    calendar: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M7 3v4m10-4v4M3 10h18m-13 5h2" /></>,
    link: <path d="m9 15 6-6m-5-1 3-3a4.3 4.3 0 0 1 6 6l-3 3m-2 2-3 3a4.3 4.3 0 0 1-6-6l3-3" />,
    book: <path d="M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14" />,
    sliders: <><path d="M2 5h11m4 0h5M2 12h4m4 0h12M2 19h9m4 0h7" /><circle cx="15" cy="5" r="2" /><circle cx="8" cy="12" r="2" /><circle cx="13" cy="19" r="2" /></>,
    tag: <path d="M2 14 14 2h8v8L10 22ZM18 6h.01" />,
    puzzle: <path d="M3 4h6a3 3 0 1 1 6 0h5v6a3 3 0 1 1 0 6v4h-6a3 3 0 1 0-6 0H3v-6a3 3 0 1 0 0-6Z" />,
    pipeline: <><circle cx="12" cy="5" r="3" /><circle cx="5" cy="19" r="3" /><circle cx="19" cy="19" r="3" /><path d="M12 8c0 5-7 2-7 8m7-8c0 5 7 2 7 8" /></>,
    monitor: <><rect x="2" y="3" width="20" height="15" rx="2" /><path d="M12 18v3m-4 0h8" /></>,
    target: <><circle cx="12" cy="12" r="10" /><circle cx="12" cy="12" r="6" /><circle cx="12" cy="12" r="2" /></>,
    bolt: <path d="M14 1 3 14h8l-1 9 11-14h-8Z" />,
    list: <path d="M3 5h1m5 0h12M3 12h1m5 0h12M3 19h1m5 0h12" />,
    cloud: <path d="M6 20a5 5 0 0 1-1-10 7 7 0 0 1 14 1 4.5 4.5 0 0 1 0 9Z" />,
    folder: <path d="M2 20V4h7l3 3h10v13ZM2 10h20" />,
    history: <path d="M3 12a9 9 0 1 1 2.5 6M1 9l2 3 3-3m6-2v5l3 2" />,
    chevron: <path d="m5 9 7 7 7-7" />,
    flag: <path d="M4 22V3m0 1c6-5 10 4 17-1l-3 5 3 5c-7 5-11-4-17 1" />,
    box: <path d="m12 2 10 5v10l-10 5-10-5V7Zm0 20V12L2 7m10 5 10-5" />,
    bars: <path strokeWidth="4" strokeLinecap="butt" d="M5 21v-8m7 8V7m7 14V3" />,
    code: <path d="m7 6-5 6 5 6m10-12 5 6-5 6m-3-15-4 18" />,
    copy: <><rect x="8" y="8" width="13" height="13" rx="2" /><path d="M16 8V3H3v13h5" /></>,
    bulb: <path d="M9 21h6m-6-4h6c0-3 4-4 4-9a7 7 0 0 0-14 0c0 5 4 6 4 9Z" />,
    grid: <><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /></>,
    plus: <><path d="M12 5v14" /><path d="M5 12h14" /></>,
    inbox: <><path d="M4 4h16l1 11h-5l-2 3h-4l-2-3H3L4 4Z" /><path d="M3 15h5l2 3h4l2-3h5" /></>,
    database: <><ellipse cx="12" cy="5" rx="8" ry="3" /><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5" /><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" /></>,
    search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 4.5 4.5" /></>,
    settings: <><circle cx="12" cy="12" r="3" /><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.7a8 8 0 0 1-1.7 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.8-1l-1.6.7-1.4-2.4L7 15a8 8 0 0 1 0-2l-1.4-1.1L7 9.5l1.7.7a8 8 0 0 1 1.7-1l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.8 1l1.6-.7 1.4 2.4L19.4 13a8 8 0 0 1 0 2Z" /></>,
    beetle: <><rect x="6" y="6" width="12" height="15" rx="5" /><path d="m8 6-2-3m10 3 2-3M12 6V2M3 10h3m-4 5h4m-2 5 3-2m14-8h-6m7 5h-7m5 5-3-2" /></>,
    bug: <><path d="M8 9h8a3 3 0 0 1 3 3v4a5 5 0 0 1-10 0v-4a3 3 0 0 1 3-3Z" /><path d="M10 9V7a2 2 0 0 1 4 0v2M5 13h4m6 0h4M5 18h4m6 0h4M7 6l2 2m8-2-2 2" /></>,
    activity: <><path d="M3 12h4l3-8 4 16 3-8h4" /></>,
    alert: <><path d="m12 3 9 16H3L12 3Z" /><path d="M12 9v4m0 3h.01" /></>,
    check: <><path d="m5 12 4 4L19 6" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    upload: <><path d="M12 16V4m-5 5 5-5 5 5" /><path d="M4 16v4h16v-4" /></>,
    arrow: <><path d="M5 12h14m-6-6 6 6-6 6" /></>,
    back: <><path d="M19 12H5m6-6-6 6 6 6" /></>,
    close: <><path d="m6 6 12 12M18 6 6 18" /></>,
    file: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" /><path d="M14 2v6h6M8 13h8m-8 4h8" /></>,
    sparkles: <><path d="m12 3 1.7 5.3L19 10l-5.3 1.7L12 17l-1.7-5.3L5 10l5.3-1.7L12 3Z" /><path d="m19 14 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14Z" /></>,
    menu: <><path d="M4 6h16M4 12h16M4 18h16" /></>,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5Z" /><path d="m3 12 9 5 9-5M3 16l9 5 9-5" /></>,
    shield: <><path d="M12 2 4 5v6c0 5.2 3.4 9.9 8 11 4.6-1.1 8-5.8 8-11V5l-8-3Z" /></>,
    cpu: <><rect x="5" y="5" width="14" height="14" rx="2" /><rect x="9" y="9" width="6" height="6" /><path d="M9 1v4M15 1v4M9 19v4M15 19v4M1 9h4M1 15h4M19 9h4M19 15h4" /></>,
    eye: <><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7Z" /><circle cx="12" cy="12" r="3" /></>,
    eyeOff: <><path d="m3 3 18 18" /><path d="M10.6 10.6a3 3 0 0 0 4.2 4.2" /><path d="M9.9 5.1A10.4 10.4 0 0 1 12 5c6.4 0 10 7 10 7a16.8 16.8 0 0 1-3.3 4.3M6.6 6.6A17 17 0 0 0 2 12s3.6 7 10 7a10 10 0 0 0 4.1-.9" /></>,
    trash: <><path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14" /></>,
    refresh: <><path d="M21 12a9 9 0 1 1-2.6-6.4L21 8" /><path d="M21 3v5h-5" /></>,
    growth: <><path fill="currentColor" stroke="none" d="M2 17l5-4v9H2zm7-4 4 2 1-1v8H9zm7-1 5-5v15h-5z" /><path strokeWidth="2.4" d="m2 13 6-5 4 2 9-8m-6 0h6v6" /></>,
    verified: <><path d="M12 2 3 5v7q0 6 9 10 9-4 9-10V5Z" fill="currentColor" /><path d="m7.8 12 2.8 2.8 5.8-6" stroke="white" /></>,
    editFile: <><path d="M11 21H4V3h11l4 4v3m-5-7v5h5M8 11h5m-5 4h3" /><path d="m13 21 1-4 6-6 3 3-6 6z" /></>,
    trend: <><path d="M3 17l6-6 4 4 8-8" /><path d="M17 7h4v4" /></>,
  }

  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name] || paths.bug}
    </svg>
  )
}

export function Snippet({ text, title, caption }) {
  const [feedback, setFeedback] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setFeedback('Copied')
    } catch {
      setFeedback('Select text to copy')
    }
  }
  return <div className="bh-snippet">
    <button type="button" aria-label={'Copy ' + title} onClick={copy}>
      <span role="status">{feedback}</span><Icon name="copy" size={15} />
    </button>
    {caption && <div className="snippet-caption">{caption}</div>}
    <pre>{caption && <span aria-hidden="true" className="snippet-lines">{Array.from(
      { length: text.split('\n').length }, (_, index) => index + 1
    ).join('\n')}</span>}{text}</pre>
  </div>
}

export function PageHeader({ eyebrow, title, subtitle, actions }) {
  return (
    <div className="section-intro section-intro-row">
      <div>
        {eyebrow && <span className="eyebrow">{eyebrow}</span>}
        <h2>{title}</h2>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {actions && <div className="header-actions">{actions}</div>}
    </div>
  )
}

export function StatCard({ icon, tone = 'blue', caption, label, value, foot }) {
  return (
    <article className="stat-card">
      <div className="stat-card-top">
        <span className={`stat-icon ${tone}`}><Icon name={icon} size={18} /></span>
        {caption && <span className="stat-caption">{caption}</span>}
      </div>
      <span className="stat-label">{label}</span>
      <strong>{value}</strong>
      {foot && <span className="stat-foot">{foot}</span>}
    </article>
  )
}

export function Callout({ tone = 'info', icon = 'alert', children }) {
  const cls = tone === 'error' ? 'failure-callout' : 'info-callout'
  return (
    <div className={cls} role={tone === 'error' ? 'alert' : 'note'}>
      <Icon name={icon} size={17} />
      <span>{children}</span>
    </div>
  )
}

export function EmptyState({ icon = 'inbox', title, description, action, compact = false }) {
  return (
    <div className={`empty-state ${compact ? 'mini-empty' : ''}`}>
      <span className="empty-icon"><Icon name={icon} size={22} /></span>
      {title && <strong>{title}</strong>}
      {description && <p>{description}</p>}
      {action}
    </div>
  )
}

export function SkeletonRows({ count = 3 }) {
  return (
    <div className="skeleton-stack" aria-busy="true" aria-label="Loading content">
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="skeleton-line" />
      ))}
    </div>
  )
}

export function Pagination({ page, totalPages, totalItems, onPageChange }) {
  if (totalPages <= 1) return null
  return (
    <div className="pagination-bar">
      <span className="result-count">Page {page} of {totalPages} ({totalItems} total)</span>
      <div className="provider-actions">
        <button type="button" className="button button-outline button-sm" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
          Previous
        </button>
        <button type="button" className="button button-outline button-sm" disabled={page >= totalPages} onClick={() => onPageChange(page + 1)}>
          Next
        </button>
      </div>
    </div>
  )
}

export function Modal({ open, title, onClose, children, footer }) {
  if (!open) return null
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={title}>
      <div className="modal-card">
        <div className="modal-header">
          <h3>{title}</h3>
          <button type="button" className="icon-btn" aria-label="Close dialog" onClick={onClose}>
            <Icon name="close" size={16} />
          </button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-footer">{footer}</div>}
      </div>
    </div>
  )
}

export function DiffViewer({ diffText }) {
  if (!diffText) return null
  const lines = diffText.replace(/\r\n?/g, '\n').replace(/\n$/, '').split('\n')
  return (
    <div className="unified-diff">
      <h3>Unified diff</h3>
      <pre className="diff-pre">
        {lines.map((line, index) => {
          let lineClass = 'diff-ctx'
          if ((index === 0 && line.startsWith('--- ')) || (index === 1 && line.startsWith('+++ ')) || line.startsWith('@@')) {
            lineClass = 'diff-hunk'
          } else if (line.startsWith('+')) {
            lineClass = 'diff-add'
          } else if (line.startsWith('-')) {
            lineClass = 'diff-del'
          }
          return (
            <span key={index} className={`diff-line ${lineClass}`}>
              {line || ' '}
            </span>
          )
        })}
      </pre>
    </div>
  )
}
