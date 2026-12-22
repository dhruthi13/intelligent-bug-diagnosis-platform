import React from 'react'
import { Icon } from './ui'
import './ArchitecturePage.css'

const components = [
  { label: 'Data layer', title: 'SQLite', detail: 'Bug reports · User records', icon: 'database', tone: 'indigo' },
  { label: 'API layer', title: 'FastAPI', detail: 'Backend APIs · Validation', icon: 'code', tone: 'blue' },
  { label: 'Orchestration', title: 'AgentOrchestrator', detail: 'Five-agent pipeline', icon: 'layers', tone: 'purple' },
  { label: 'Storage & vectors', title: 'SQLite + ChromaDB', detail: 'Persistent data · Embeddings', icon: 'database', tone: 'blue' },
]

const layers = [
  {
    title: 'Presentation & Auth Layer',
    icon: 'monitor',
    items: [
      'React 19 and Vite power bug submission and review.',
      'Users can register, sign in and reset passwords via email.',
      'HttpOnly session cookies and roles control workspace access.',
    ],
  },
  {
    title: 'FastAPI & Isolation Layer',
    icon: 'code',
    items: [
      'REST endpoints accept reports and return diagnosis results.',
      'Pydantic validates inputs. PBKDF2-SHA256 protects passwords.',
      'Ownership checks isolate user reports and analytics.',
    ],
  },
  {
    title: 'Five-Agent Orchestrator',
    icon: 'pipeline',
    items: [
      'Agent 1 · Triage identifies severity, priority and component.',
      'Agent 2 · Log Analysis traces exceptions to failing code.',
      'Agent 3 · Root Cause weighs evidence from historical defects.',
      'Agent 4 · Duplicate Detection finds similar and related reports.',
      'Agent 5 · Remediation suggests fixes and validation steps.',
    ],
  },
  {
    title: 'RAG, Vector Store & Persistence',
    icon: 'database',
    items: [
      'Imports historical defects from Mozilla, Apache and Eclipse.',
      'Embeds report chunks with all-MiniLM-L6-v2.',
      'Searches ChromaDB for relevant defects and resolutions.',
      'Indexes confirmed fixes after administrator approval.',
      'Stores reports, findings, approvals and evaluations in SQLite.',
    ],
  },
]

export default function ArchitecturePage() {
  return (
    <section className="architecture-overview" aria-labelledby="architecture-heading">
      <header className="architecture-banner">
        <span>Architecture overview</span>
        <h2 id="architecture-heading">System Architecture</h2>
        <p>Application layers, data stores and the five-agent diagnosis pipeline</p>
      </header>
      <ul className="architecture-components" aria-label="Core components">
        {components.map(({ label, title, detail, icon, tone }) => (
          <li key={title} className={`architecture-node architecture-${tone}`}>
            <span className="architecture-icon"><Icon name={icon} /></span>
            <div>
              <span>{label}</span>
              <strong>{title}</strong>
              <p>{detail}</p>
            </div>
          </li>
        ))}
      </ul>
      <div className="architecture-layers">
        {layers.map(({ title, icon, items }, index) => (
          <article key={title}>
            <span className="architecture-icon"><Icon name={icon} /></span>
            <div>
              <h3>{index + 1}. {title}</h3>
              <ul>
                {items.map(item => <li key={item}>{item}</li>)}
              </ul>
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}
