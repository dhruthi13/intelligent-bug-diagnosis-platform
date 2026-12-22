import React, { useState } from 'react'
import { Callout, Icon } from './ui'

export function AuthScreen({
  mode,
  setMode,
  loading,
  onLogin,
  onRegister,
  onForgotPassword,
  onResetPassword,
  initialResetToken = '',
}) {
  const [loginForm, setLoginForm] = useState({ username: '', password: '', remember_me: true })
  const [registerForm, setRegisterForm] = useState({
    full_name: '',
    username: '',
    email: '',
    password: '',
    confirm_password: '',
  })
  const [forgotEmail, setForgotEmail] = useState('')
  const [forgotStatus, setForgotStatus] = useState(null)
  const [resetForm, setResetForm] = useState({
    token: initialResetToken,
    new_password: '',
    confirm_password: '',
  })
  const [showPassword, setShowPassword] = useState(false)
  const [localError, setLocalError] = useState('')

  const switchMode = (nextMode) => {
    setLocalError('')
    setForgotStatus(null)
    setMode(nextMode)
  }

  const handleLoginSubmit = (event) => {
    event.preventDefault()
    setLocalError('')
    if (loginForm.username.trim().length < 3) {
      setLocalError('Enter a valid username or email address.')
      return
    }
    onLogin(loginForm)
  }

  const handleRegisterSubmit = (event) => {
    event.preventDefault()
    setLocalError('')
    if (registerForm.full_name.trim().length < 2) {
      setLocalError('Full name must be at least 2 characters.')
      return
    }
    if (registerForm.password.length < 8) {
      setLocalError('Password must be at least 8 characters long.')
      return
    }
    if (registerForm.password !== registerForm.confirm_password) {
      setLocalError('Passwords do not match.')
      return
    }
    onRegister(registerForm)
  }

  const handleForgotSubmit = async (event) => {
    event.preventDefault()
    setLocalError('')
    setForgotStatus(null)
    const result = await onForgotPassword(forgotEmail.trim())
    if (result) setForgotStatus(result)
  }

  const handleResetSubmit = async (event) => {
    event.preventDefault()
    setLocalError('')
    if (resetForm.token.trim().length < 16) {
      setLocalError('Enter a valid password reset token.')
      return
    }
    if (resetForm.new_password.length < 8) {
      setLocalError('New password must be at least 8 characters long.')
      return
    }
    if (resetForm.new_password !== resetForm.confirm_password) {
      setLocalError('Passwords do not match.')
      return
    }
    const ok = await onResetPassword({
      token: resetForm.token.trim(),
      new_password: resetForm.new_password,
    })
    if (ok) {
      setResetForm({ token: '', new_password: '', confirm_password: '' })
      switchMode('login')
    }
  }

  return (
    <div className="auth-shell">
      <div className="auth-showcase">
        <div className="auth-brand">
          <span className="brand-mark"><Icon name="bug" size={24} /></span>
          <div>
            <strong>Bug Diagnosis</strong>
            <small>INTELLIGENT PLATFORM</small>
          </div>
        </div>
        <div className="auth-hero-copy">
          <span className="welcome-kicker"><span className="live-dot" /> FIVE-AGENT RAG WORKSPACE</span>
          <h1>Diagnose defects faster with evidence-backed multi-agent AI.</h1>
          <p>
            Submit bug reports and logs, correlate historical knowledge from ChromaDB, detect duplicates,
            inspect root-cause hypotheses, and review code fixes in one isolated workspace.
          </p>
        </div>
        <div className="auth-feature-list">
          <div><Icon name="sparkles" size={16} /><span>5-Agent Pipeline: Triage, Logs, Root Cause, Duplicate &amp; Remediation</span></div>
          <div><Icon name="database" size={16} /><span>Semantic RAG Knowledge Base with Controlled Growth Approval</span></div>
          <div><Icon name="shield" size={16} /><span>Session-Secured Endpoints &amp; Per-Account Data Isolation</span></div>
        </div>
      </div>

      <main className="auth-panel">
        <div className="auth-card">
          <div className="auth-card-tabs" role="tablist" aria-label="Authentication mode">
            <button type="button" role="tab" aria-selected={mode === 'login'} className={mode === 'login' ? 'active' : ''} onClick={() => switchMode('login')}>Sign in</button>
            <button type="button" role="tab" aria-selected={mode === 'register'} className={mode === 'register' ? 'active' : ''} onClick={() => switchMode('register')}>Create account</button>
            <button type="button" role="tab" aria-selected={mode === 'forgot' || mode === 'reset'} className={mode === 'forgot' || mode === 'reset' ? 'active' : ''} onClick={() => switchMode('forgot')}>Recover</button>
          </div>

          {localError && <Callout tone="error">{localError}</Callout>}

          {mode === 'login' && (
            <form className="auth-form-stack" onSubmit={handleLoginSubmit}>
              <div>
                <h2>Sign in to your workspace</h2>
                <p className="muted-copy">Use your registered username or email address.</p>
              </div>
              <label className="field-label">
                Email or username
                <input
                  value={loginForm.username}
                  onChange={(event) => setLoginForm((prev) => ({ ...prev, username: event.target.value }))}
                  placeholder="name@company.com or username"
                  autoComplete="username"
                  required
                />
              </label>
              <label className="field-label">
                Password
                <div className="password-field">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={loginForm.password}
                    onChange={(event) => setLoginForm((prev) => ({ ...prev, password: event.target.value }))}
                    placeholder="Enter your password"
                    autoComplete="current-password"
                    required
                  />
                  <button
                    type="button"
                    className="password-toggle"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    onClick={() => setShowPassword((prev) => !prev)}
                  >
                    <Icon name={showPassword ? 'eyeOff' : 'eye'} size={16} />
                  </button>
                </div>
              </label>
              <div className="auth-row-between">
                <label className="provider-toggle">
                  <input
                    type="checkbox"
                    checked={loginForm.remember_me}
                    onChange={(event) => setLoginForm((prev) => ({ ...prev, remember_me: event.target.checked }))}
                  />
                  Remember me (7 days)
                </label>
                <button type="button" className="text-button" onClick={() => switchMode('forgot')}>
                  Forgot password?
                </button>
              </div>
              <button type="submit" className="button button-primary button-full" disabled={loading}>
                {loading ? <><span className="spinner" /> Signing in…</> : 'Sign in'}
              </button>
              <p className="auth-switch-copy">
                New to the platform?{' '}
                <button type="button" className="text-button" onClick={() => switchMode('register')}>
                  Create an account
                </button>
              </p>
            </form>
          )}

          {mode === 'register' && (
            <form className="auth-form-stack" onSubmit={handleRegisterSubmit}>
              <div>
                <h2>Create an account</h2>
                <p className="muted-copy">First registered user receives administrator privileges; subsequent users are isolated standard accounts.</p>
              </div>
              <label className="field-label">
                Full name <span className="required">*</span>
                <input
                  value={registerForm.full_name}
                  onChange={(event) => setRegisterForm((prev) => ({ ...prev, full_name: event.target.value }))}
                  placeholder="Alex Morgan"
                  required
                  minLength={2}
                />
              </label>
              <label className="field-label">
                Email <span className="required">*</span>
                <input
                  type="email"
                  value={registerForm.email}
                  onChange={(event) => setRegisterForm((prev) => ({ ...prev, email: event.target.value }))}
                  placeholder="alex@example.com"
                  autoComplete="email"
                  required
                />
              </label>
              <label className="field-label">
                Username (optional)
                <input
                  value={registerForm.username}
                  onChange={(event) => setRegisterForm((prev) => ({ ...prev, username: event.target.value }))}
                  placeholder="alex_morgan"
                  autoComplete="username"
                />
                <small>Leave blank to derive automatically from email.</small>
              </label>
              <label className="field-label">
                Password <span className="required">*</span>
                <div className="password-field">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={registerForm.password}
                    onChange={(event) => setRegisterForm((prev) => ({ ...prev, password: event.target.value }))}
                    placeholder="Minimum 8 characters"
                    autoComplete="new-password"
                    required
                    minLength={8}
                  />
                  <button
                    type="button"
                    className="password-toggle"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    onClick={() => setShowPassword((prev) => !prev)}
                  >
                    <Icon name={showPassword ? 'eyeOff' : 'eye'} size={16} />
                  </button>
                </div>
              </label>
              <label className="field-label">
                Confirm password <span className="required">*</span>
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={registerForm.confirm_password}
                  onChange={(event) => setRegisterForm((prev) => ({ ...prev, confirm_password: event.target.value }))}
                  placeholder="Re-enter password"
                  autoComplete="new-password"
                  required
                  minLength={8}
                />
              </label>
              <button type="submit" className="button button-primary button-full" disabled={loading}>
                {loading ? <><span className="spinner" /> Creating account…</> : 'Create account'}
              </button>
            </form>
          )}

          {mode === 'forgot' && (
            <form className="auth-form-stack" onSubmit={handleForgotSubmit}>
              <div>
                <h2>Forgot password</h2>
                <p className="muted-copy">Request a 15-minute password reset token sent via configured SMTP email.</p>
              </div>
              <label className="field-label">
                Registered email
                <input
                  type="email"
                  value={forgotEmail}
                  onChange={(event) => setForgotEmail(event.target.value)}
                  placeholder="alex@example.com"
                  required
                />
              </label>
              {forgotStatus && (
                <Callout tone={forgotStatus.smtp_configured ? 'info' : 'error'}>
                  {forgotStatus.message}
                </Callout>
              )}
              <button type="submit" className="button button-primary button-full" disabled={loading}>
                {loading ? <><span className="spinner" /> Sending…</> : 'Request reset link'}
              </button>
              <div className="auth-row-between">
                <button type="button" className="text-button" onClick={() => switchMode('reset')}>
                  Already have a reset token?
                </button>
                <button type="button" className="text-button" onClick={() => switchMode('login')}>
                  Back to sign in
                </button>
              </div>
            </form>
          )}

          {mode === 'reset' && (
            <form className="auth-form-stack" onSubmit={handleResetSubmit}>
              <div>
                <h2>Reset password</h2>
                <p className="muted-copy">Enter your single-use reset token and choose a new password.</p>
              </div>
              <label className="field-label">
                Reset token
                <input
                  type="password"
                  autoComplete="off"
                  value={resetForm.token}
                  onChange={(event) => setResetForm((prev) => ({ ...prev, token: event.target.value }))}
                  placeholder="Paste reset token from email"
                  required
                />
              </label>
              <label className="field-label">
                New password
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={resetForm.new_password}
                  onChange={(event) => setResetForm((prev) => ({ ...prev, new_password: event.target.value }))}
                  placeholder="Minimum 8 characters"
                  required
                  minLength={8}
                />
              </label>
              <label className="field-label">
                Confirm new password
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={resetForm.confirm_password}
                  onChange={(event) => setResetForm((prev) => ({ ...prev, confirm_password: event.target.value }))}
                  placeholder="Re-enter new password"
                  required
                  minLength={8}
                />
              </label>
              <button type="submit" className="button button-primary button-full" disabled={loading}>
                {loading ? <><span className="spinner" /> Resetting…</> : 'Reset password'}
              </button>
              <button type="button" className="text-button" onClick={() => switchMode('login')}>
                Back to sign in
              </button>
            </form>
          )}
        </div>
      </main>
    </div>
  )
}
