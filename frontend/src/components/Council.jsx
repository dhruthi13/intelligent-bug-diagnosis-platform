import React, { useMemo, useRef } from 'react'
import { Icon } from './ui'
import './Council.css'

export function CouncilHeader() {
  return (
    <header className="arena-hero">
      <svg className="arena-waves" viewBox="0 0 900 140" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id="arena-sky" x2="1" y2=".6">
            <stop stopColor="#b2e1ff" stopOpacity=".14" />
            <stop offset=".5" stopColor="#80b7ff" stopOpacity=".48" />
            <stop offset="1" stopColor="#ab91ff" stopOpacity=".25" />
          </linearGradient>
        </defs>
        <path fill="url(#arena-sky)" d="M0 140C130 140 248 -29 440 37S680 117 900 71V140Z" />
        <path fill="url(#arena-sky)" d="M220 140C530 140 660 -133 900 45V140Z" />
      </svg>
      <span className="arena-badge"><Icon name="layers" size={32} /></span>
      <div>
        <strong>Multi-Model Review</strong>
        <h1>Multi-LLM Council &amp; Evaluation Arena</h1>
        <p>Only configured and tested providers can participate. Results are proposed assessments, not verified fixes.</p>
      </div>
    </header>
  )
}

// Highlight only a presentation layer. The native editor owns selection, undo and the exact input.
function highlight(source, language) {
  const comments = language === 'Python' ? '#.*' : language === 'SQL' ? '--.*' : '//.*'
  const tokens = new RegExp(comments + '|' + /"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\b\d+(?:\.\d+)?\b|\b[a-zA-Z_]\w*/.source, 'g')
  const parts = []
  let offset = 0
  for (const match of source.matchAll(tokens)) {
    const word = match[0]
    const end = match.index + word.length
    let kind
    if (/^(#|\/\/|--)/.test(word)) kind = 'comment'
    else if (/^['"]/.test(word)) kind = 'string'
    else if (/^\d/.test(word)) kind = 'number'
    else if (/^(def|class|function|const|let|var|import|from|public|private|static|void|int|string|select|where|insert|update|join)$/i.test(word)) kind = 'definition'
    else if (/^(if|else|elif|return|try|except|catch|throw|raise|for|in|while|true|false|none|null|new|async|await|break|continue)$/i.test(word)) kind = 'keyword'
    else if (source[end] === '(') kind = 'function'
    if (!kind) continue
    parts.push(source.slice(offset, match.index), <span className={'token-' + kind} key={match.index}>{word}</span>)
    offset = end
  }
  parts.push(source.slice(offset), '\n')
  return parts
}

export function CouncilSource({ value, language, onChange }) {
  const gutter = useRef(null)
  const mirror = useRef(null)
  const lines = useMemo(() => value.split('\n').map((_, i) => i + 1), [value])
  const colored = useMemo(() => highlight(value, language), [value, language])
  function sync({ currentTarget }) {
    gutter.current.scrollTop = currentTarget.scrollTop
    mirror.current.scrollTop = currentTarget.scrollTop
    mirror.current.scrollLeft = currentTarget.scrollLeft
  }
  return (
    <div className="arena-editor" style={{ '--digits': String(lines.length).length }}>
      <pre aria-hidden="true" ref={gutter} className="arena-lines">{lines.join('\n')}</pre>
      <div className="arena-source">
        <pre aria-hidden="true" ref={mirror}>{colored}</pre>
        <textarea id="arena-code" spellCheck={false} autoCapitalize="off" autoCorrect="off"
          wrap="off" value={value} onChange={onChange} onScroll={sync} />
      </div>
    </div>
  )
}
