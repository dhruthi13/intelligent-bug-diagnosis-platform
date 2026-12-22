import React from 'react'
import { EmptyState, Icon } from './ui'
import './EvaluationPage.css'

const metrics = [
  ['severity', 'Severity classification'],
  ['priority', 'Priority assignment'],
  ['component', 'Component identification'],
  ['exception_type', 'Exception type extraction'],
  ['file_name', 'Failure file extraction'],
  ['method_name', 'Failure method extraction'],
  ['line_number', 'Failure line extraction'],
  ['code_path', 'Code path extraction'],
]

function percent(value, digits = 0) {
  return Number.isFinite(value) ? (value * 100).toFixed(digits) + '%' : 'Not evaluated'
}

function SummaryCard({ tone, icon, label, value, children }) {
  return (
    <article className={`eval-card eval-stat eval-${tone}`}>
      <span className="eval-icon"><Icon name={icon} /></span>
      <div>
        <h2>{label}</h2>
        <strong>{value}</strong>
        <p>{children}</p>
      </div>
    </article>
  )
}

function MetricBars({ scores = {} }) {
  return (
    <section className="eval-card eval-benchmark">
      <div className="eval-heading">
        <span className="eval-icon"><Icon name="bars" /></span>
        <h2>Triage &amp; Log Analysis benchmark metrics</h2>
        <small>Only cases with ground truth labels are scored.</small>
      </div>
      <dl>
        {metrics.map(([key, label]) => {
          const item = scores[key]
          const measured = item?.total > 0 && Number.isFinite(item.accuracy)
          return (
            <div key={key}>
              <dt>{label}</dt>
              <dd>
                <span className="eval-track" aria-hidden="true">
                  {measured && <span style={{ width: percent(item.accuracy, 2) }} />}
                </span>
                <strong>{measured ? `${percent(item.accuracy)} (${item.correct}/${item.total})` : 'Not evaluated'}</strong>
              </dd>
            </div>
          )
        })}
      </dl>
    </section>
  )
}

function Details({ icon, title, tone, rows, children }) {
  return (
    <section className={`eval-card eval-detail eval-${tone}`}>
      <span className="eval-icon"><Icon name={icon} /></span>
      <div>
        <h2>{title}</h2>
        {children}
        {rows.length ? (
          <dl>
            {rows.map(([label, value]) => (
              <div key={label}><dt>{label}:</dt> <dd>{value}</dd></div>
            ))}
          </dl>
        ) : <p>Not evaluated</p>}
      </div>
    </section>
  )
}

function timingLabel(key) {
  const label = key.replace(/_ms$/, '').replaceAll('_', ' ')
  return label.charAt(0).toUpperCase() + label.slice(1)
}

function CaseTable({ cases }) {
  return (
    <section className="eval-card eval-cases">
      <div className="eval-heading">
        <span className="eval-icon"><Icon name="file" /></span>
        <h2 id="eval-results-title">M2 benchmark case results</h2>
        <small>{cases.length} {cases.length === 1 ? 'case' : 'cases'}</small>
      </div>
      {cases.length ? (
        <div className="eval-scroll" tabIndex={0} role="region" aria-labelledby="eval-results-title">
          <table aria-labelledby="eval-results-title">
            <thead>
              <tr>
                <th scope="col">Case ID</th>
                <th scope="col">Language</th>
                <th scope="col">Title</th>
                <th scope="col">Expected / Predicted severity</th>
                <th scope="col">Expected / Predicted exception</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {cases.map(item => (
                <tr key={item.id}>
                  <th scope="row">{item.id}</th>
                  <td>{item.language || 'Unknown'}</td>
                  <td>{item.title}</td>
                  <td data-label="Expected / Predicted severity">{item.expected_severity || 'N/A'} / <b>{item.predicted_severity || 'None'}</b></td>
                  <td data-label="Expected / Predicted exception">{item.expected_exception || 'N/A'} / <b>{item.predicted_exception || 'None'}</b></td>
                  <td><span className={item.passed ? 'eval-pass' : 'eval-fail'}>{item.passed ? 'Passed' : 'Mismatch'}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <p>No benchmark cases available.</p>}
    </section>
  )
}

export default function EvaluationPage({ summary }) {
  if (!summary) return <EmptyState icon="activity" title="Evaluation metrics unavailable" description="Refresh metrics to load the current benchmark results." />

  const duplicate = summary.duplicate_classification || {}
  const cases = summary.m2_cases || []
  const diagnosis = Object.entries(summary.offline_metrics || {}).map(([label, value]) => [label, percent(value, 1)])
  const timings = Object.entries(summary.timings_ms || {}).map(([key, item]) => [
    timingLabel(key), Number.isFinite(item?.median) ? item.median.toFixed(2) + ' ms' : 'Not evaluated',
  ])

  return (
    <div className="eval-report">
      <div className="eval-summary">
        <SummaryCard tone="violet" icon="cpu" label="Labeled evaluation cases" value={summary.m2_benchmark_size ?? cases.length}>
          Multiple languages and incomplete logs
        </SummaryCard>
        <SummaryCard tone="green" icon="check" label="Duplicate classification" value={duplicate.total ? percent(duplicate.accuracy) : 'Not evaluated'}>
          {duplicate.correct ?? 0} / {duplicate.total ?? 0} pairs classified correctly
        </SummaryCard>
        <SummaryCard tone="blue" icon="layers" label="Submitted bugs analyzed" value={`${summary.submitted_bugs_analyzed ?? 0} / ${summary.submitted_bugs_total ?? 0}`}>
          {summary.knowledge_base?.record_count ?? 0} KB records indexed
        </SummaryCard>
      </div>
      <MetricBars scores={summary.m2_metrics} />
      <div className="eval-details">
        <Details tone="violet" icon="database" title="Isolated diagnosis benchmarks" rows={diagnosis}>
          <p>{summary.demo_count ?? 0} demos · {summary.scale_records ?? 0} public records at peak scale. Alignment checks required terms.</p>
        </Details>
        <Details tone="blue" icon="clock" title="Median processing time" rows={timings} />
      </div>
      <CaseTable cases={cases} />
    </div>
  )
}
