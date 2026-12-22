import React from 'react'
import { Icon } from './ui'
import './Sidebar.css'

const navSections = [
  {
    caption: 'WORKSPACE',
    items: [
      { id: 'dashboard', label: 'Overview Dashboard', icon: 'grid' },
      { id: 'submit', label: 'Submit Bug', icon: 'plus' },
      { id: 'history', label: 'Bug History', icon: 'message' },
    ],
  },
  {
    caption: 'INTELLIGENCE',
    items: [
      { id: 'codefix', label: 'Code Fix & Diff', icon: 'file' },
      { id: 'council', label: 'Multi-LLM Council', icon: 'sparkles' },
      { id: 'analytics', label: 'Defect Pattern Analytics', icon: 'activity' },
      { id: 'knowledge', label: 'Historical Knowledge Base', icon: 'database' },
      { id: 'growth', label: 'Knowledge Base Growth', icon: 'trend' },
      { id: 'search', label: 'Semantic Search', icon: 'search' },
    ],
  },
  {
    caption: 'SYSTEM',
    items: [
      { id: 'evaluation', label: 'Evaluation & Testing', icon: 'checkSquare' },
      { id: 'architecture', label: 'System Architecture', icon: 'box' },
      { id: 'system', label: 'System Information', icon: 'gear' },
      { id: 'auth', label: 'Settings & Account', icon: 'gear' },
    ],
  },
]

export default function Sidebar({ activePage, navigate, user, bugCount, open, onClose }) {
  const current = activePage === 'bug-detail' ? 'history' : activePage
  return <>
    {open && <div className="sidebar-backdrop" onClick={onClose} />}
    <aside id="workspace-sidebar" className={open ? 'sidebar sidebar-open' : 'sidebar'}
      onKeyDown={event => { if (open && event.key === 'Escape') onClose() }}>
      <div className="brand-block">
        <div className="brand-mark"><Icon name="bug" /></div>
        <div className="brand-copy"><strong>Bug Diagnosis</strong><small>INTELLIGENT PLATFORM</small></div>
        <button className="mobile-close" type="button" aria-label="Close navigation" onClick={onClose}><Icon name="close" /></button>
      </div>
      <nav className="nav-menu" aria-label="Main navigation">
        {navSections.map(({ caption, items }) => (
          <div key={caption} className="nav-section">
            <div className="nav-caption">{caption}</div>
            <div className="nav-group">
              {items.map(item => (
                <button key={item.id} type="button" className="nav-button"
                  aria-current={current === item.id ? 'page' : undefined}
                  onClick={() => navigate(item.id)}>
                  <Icon name={item.icon} />
                  <span>{item.label}</span>
                  {item.id === 'history' && bugCount > 0 && <small className="nav-count">{bugCount}</small>}
                </button>
              ))}
            </div>
          </div>
        ))}
      </nav>
      <div className="sidebar-health">
        <span className="health-icon"><Icon name="shield" /></span>
        <div><strong title={user.full_name || user.username}>{user.full_name || user.username}</strong><small>{user.role} session</small></div>
        <span className="health-dot" />
      </div>
      <div className="sidebar-footer">Intelligent Bug Diagnosis <span>Local workspace</span></div>
    </aside>
  </>
}
