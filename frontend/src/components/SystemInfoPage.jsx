import React from 'react'
import { Icon } from './ui'
import './SystemInfoPage.css'

function StatusCard({ icon, tone, title, children }) {
  return (
    <article className={`platform-card platform-${tone}`}>
      <span className="platform-icon"><Icon name={icon} /></span>
      <div>
        <h3>{title}</h3>
        <p>{children}</p>
      </div>
    </article>
  )
}

function providerStatus(info) {
  if (!info.configured) return 'Not configured'
  if (!info.enabled) return 'Disabled'
  return info.available ? 'Available' : 'Unavailable'
}

function ProviderTable({ providers }) {
  return (
    <section className="platform-panel provider-panel" aria-labelledby="provider-heading">
      <header>
        <span className="platform-icon"><Icon name="layers" /></span>
        <h2 id="provider-heading">Multi-LLM provider status</h2>
        <p>Availability reflects the latest connection test.</p>
      </header>
      {providers.length ? (
        <table aria-labelledby="provider-heading">
          <thead>
            <tr><th scope="col">Provider</th><th scope="col">Configured</th><th scope="col">Status</th><th scope="col">Model</th></tr>
          </thead>
          <tbody>
            {providers.map(([name, info]) => {
              const status = providerStatus(info)
              return (
                <tr key={name}>
                  <th scope="row">{name}</th>
                  <td data-label="Configured">{info.configured ? 'Yes' : 'No'}</td>
                  <td><span className="provider-badge" data-status={status}>{status}</span></td>
                  <td data-label="Model">{info.model || 'Default'}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      ) : <p>No provider status reported.</p>}
    </section>
  )
}

export default function SystemInfoPage({ systemInfo, loading, onRefresh }) {
  const providers = Object.entries(systemInfo?.llm_providers || {})
  const available = providers.filter(([, info]) => providerStatus(info) === 'Available').length
  const kb = systemInfo?.knowledge_base
  const connected = systemInfo?.database_connected
  const smtp = systemInfo?.smtp_configured

  return (
    <div className="platform-info">
      <section className="platform-panel" aria-labelledby="platform-heading" aria-busy={loading}>
        <header>
          <h2 id="platform-heading">Platform status</h2>
          <button type="button" className="button platform-refresh" onClick={onRefresh} disabled={loading}>
            <Icon name="refresh" /> {loading ? 'Refreshing…' : 'Refresh'}
          </button>
        </header>
        {systemInfo ? (
          <div className="platform-cards">
            <StatusCard tone="blue" icon="layers" title={`${systemInfo.project || 'Application'}${systemInfo.version ? ' v' + systemInfo.version : ''}`}>
              Application version
            </StatusCard>
            <StatusCard tone={connected === false ? 'red' : 'green'} icon="database" title={`System store (${systemInfo.database || 'Unknown'})`}>
              {connected == null ? 'Unknown' : connected ? 'Connected' : 'Disconnected'}
            </StatusCard>
            <StatusCard tone="violet" icon="database" title={`Vector store (${systemInfo.vector_store || 'Unknown'})`}>
              {kb?.record_count ?? '—'} records · {kb?.chunk_count ?? '—'} chunks
              {systemInfo.embedding_model && <span className="platform-model" title="Embedding model">{systemInfo.embedding_model}</span>}
            </StatusCard>
            <StatusCard tone="amber" icon="share" title="LLM endpoints">
              {providers.length ? `${available} of ${providers.length} providers available` : 'No status reported'}
            </StatusCard>
            <StatusCard tone="blue" icon="gear" title="SMTP password reset">
              {smtp == null ? 'Unknown' : smtp ? 'Configured' : 'Not configured (.env)'}
            </StatusCard>
          </div>
        ) : <p role="status">{loading ? 'Loading system information…' : 'System information unavailable. Select Refresh to try again.'}</p>}
      </section>
      {systemInfo && <ProviderTable providers={providers} />}
    </div>
  )
}
