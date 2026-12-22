import React from 'react'
import { EmptyState, Icon } from './ui'
import './SemanticSearch.css'

const subtitle = 'Query ChromaDB embeddings to surface related historical defects and verified resolutions.'

export function SearchTitle() {
  return (
    <div className="search-title">
      <span className="search-orb"><Icon name="search" /></span>
      <div>
        <h1>Semantic Search</h1>
        <p>{subtitle}</p>
      </div>
    </div>
  )
}

function RankedMatches({ results }) {
  return (
    <div className="search-results" aria-live="polite">
      <div className="results-heading">
        <div><span className="eyebrow">SEARCH RESULTS</span><h3>Ranked historical matches</h3></div>
        <span className="result-count">{results.length} {results.length === 1 ? 'match' : 'matches'}</span>
      </div>
      {results.length ? results.map(result => {
        const score = result.similarity_score == null ? null : Number(result.similarity_score)
        const percent = Number.isFinite(score) ? Math.max(0, Math.min(100, Math.round(score <= 1 ? score * 100 : score))) : null
        return (
          <article key={result.bug_id} className="result-card">
            <div className="result-topline">
              <span className="bug-id">{result.bug_id}</span>
              {percent !== null && <span className="match-score"><span>{percent}%</span> similar</span>}
            </div>
            <h3>{result.title}</h3>
            <p>{result.description}</p>
            <div className="result-meta"><strong>Resolution</strong> {result.resolution || 'No resolution recorded.'}</div>
          </article>
        )
      }) : <EmptyState icon="search" title="No similar issues found" description="Try adding more symptoms or details to your query." />}
    </div>
  )
}

export default function SemanticSearch({ query, setQuery, onSearch, loading, count, results, hasSearched, onOpenKnowledge }) {
  return (
    <section className="search-page">
      <div className="search-hero">
        <span className="search-orb"><Icon name="layers" /></span>
        <span className="eyebrow">SIMILARITY RETRIEVAL</span>
        <h2>Semantic Search</h2>
        <p>{subtitle}</p>
      </div>
      <form onSubmit={onSearch} className="semantic-search-form">
        <label htmlFor="semantic-query">Describe the bug or symptoms</label>
        <textarea id="semantic-query" rows="4" value={query} onChange={event => setQuery(event.target.value)}
          placeholder="Describe the issue, error message, or behavior you are investigating…" required />
        <div className="search-form-footer">
          <span><Icon name="file" size={17} /> Searching {count} indexed historical {count === 1 ? 'record' : 'records'}</span>
          <button type="submit" className="button button-primary" disabled={loading || !query.trim()}>
            {loading ? <><span className="spinner" /> Searching…</> : <><Icon name="search" /> Run search</>}
          </button>
        </div>
      </form>
      {hasSearched ? <RankedMatches results={results} /> : (
        <EmptyState icon="database" title="Your search starts with a knowledge base"
          description="Import a CSV or JSON dataset to find similar historical bugs."
          action={<button type="button" className="text-button" onClick={onOpenKnowledge}>Go to Knowledge Base <Icon name="arrow" size={18} /></button>} />
      )}
    </section>
  )
}
