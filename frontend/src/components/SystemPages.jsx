import React, { useState } from 'react'
import { Callout, Icon } from './ui'
import './AccountSettings.css'

export function SystemTitle({ icon, title, children }) {
  return (
    <div className="system-title">
      <span className="system-title-icon"><Icon name={icon} /></span>
      <div>
        <h1>{title}</h1>
        <p>{children}</p>
      </div>
    </div>
  )
}


const languages = ['Python', 'Java', 'JavaScript', 'TypeScript', 'C', 'C++', 'C#', 'Go', 'SQL']

function AccountHeading({ icon, title, children }) {
  return (
    <header className="account-heading">
      <span className="account-icon"><Icon name={icon} /></span>
      <div><h2>{title}</h2><p>{children}</p></div>
    </header>
  )
}

function PasswordField({ name, label, placeholder }) {
  const current = name === 'current_password'
  return (
    <label className="account-field">
      {label}
      <span className="account-control">
        <Icon name="lock" />
        <input type="password" name={name} placeholder={placeholder} required
          minLength={current ? 1 : 8} maxLength={128} autoComplete={current ? 'current-password' : 'new-password'} />
      </span>
    </label>
  )
}

export function AccountSettingsPage({ authUser, loading, onUpdatePreferences, onChangePassword, onLogout }) {
  const { username, email, full_name, role, is_active } = authUser
  const prefs = authUser.preferences || {}
  const [pwError, setPwError] = useState('')

  const handleSaveProfile = event => {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    onUpdatePreferences({
      full_name: fields.get('full_name').trim(),
      preferences: {
        ...prefs,
        sidebar_theme: fields.get('sidebar_theme'),
        default_language: fields.get('default_language'),
        use_default_language: fields.has('use_default_language'),
        compact_view: fields.has('compact_view'),
      },
    })
  }

  const handlePasswordSubmit = async event => {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    const newPassword = fields.get('new_password')
    if (newPassword.length < 8) {
      setPwError('New password must be at least 8 characters long.')
      return
    }
    if (newPassword !== fields.get('confirm_password')) {
      setPwError('New passwords do not match.')
      return
    }
    setPwError('')
    const ok = await onChangePassword({
      current_password: fields.get('current_password'),
      new_password: newPassword,
    })
    if (ok) form.reset()
  }

  return (
    <section className="account-settings">
      <header className="account-banner">
        <span className="account-icon"><Icon name="profile" /></span>
        <div className="account-identity">
          <div className="account-overline">Account information
            {full_name && full_name !== username && <span> @{username}</span>}
          </div>
          <label className="account-name" title="Edit full name">
            <input aria-label="Full name" form="account-preferences" name="full_name" autoComplete="name"
              defaultValue={full_name || username} required minLength={2} maxLength={120} />
            <Icon name="pencil" size={16} />
          </label>
          <p>{email}</p>
          <dl>
            <div><dt>Role</dt><dd>{role}</dd></div>
            <div><dt>Workspace</dt><dd>Local</dd></div>
            <div><dt>Status</dt><dd className={is_active ? 'account-active' : 'account-inactive'}>{is_active ? 'Active' : 'Inactive'}</dd></div>
          </dl>
        </div>
        <button type="button" className="button account-logout" onClick={onLogout} disabled={loading}>
          <Icon name="logout" /> Logout
        </button>
      </header>

      <div className="account-forms">
        <form id="account-preferences" onSubmit={handleSaveProfile}>
          <AccountHeading icon="profile" title="Profile & Preferences">Update your profile details and workspace preferences.</AccountHeading>
          <label className="account-field">
            Theme
            <span className="account-control">
              <Icon name="sun" />
              <select name="sidebar_theme" title="Sidebar theme" defaultValue={prefs.sidebar_theme || 'dark'}>
                <option value="dark">Dark</option>
                <option value="light">Light</option>
              </select>
              <Icon name="chevron" />
            </span>
          </label>
          <label className="account-field">
            Default programming language
            <span className="account-control">
              <Icon name="code" />
              <select name="default_language" defaultValue={prefs.default_language || 'Python'}>
                {languages.map(lang => <option key={lang}>{lang}</option>)}
              </select>
              <Icon name="chevron" />
            </span>
          </label>
          <div className="account-options">
            <label><input type="checkbox" name="use_default_language"
              defaultChecked={prefs.use_default_language ?? Boolean(prefs.default_language)} />Use this language for future tasks</label>
            <label><input type="checkbox" name="compact_view" defaultChecked={Boolean(prefs.compact_view)} />Compact bug history</label>
          </div>
          <button type="submit" className="button account-save" disabled={loading}>Save preferences</button>
        </form>

        <form onSubmit={handlePasswordSubmit} onInput={() => setPwError('')}>
          <AccountHeading icon="lock" title="Change Password">Update your workspace password.</AccountHeading>
          <input type="hidden" autoComplete="username" value={username} />
          <PasswordField name="current_password" label="Current password" placeholder="Enter current password" />
          <PasswordField name="new_password" label="New password" placeholder="Enter new password" />
          <PasswordField name="confirm_password" label="Confirm new password" placeholder="Re-enter new password" />
          {pwError && <Callout tone="error">{pwError}</Callout>}
          <button type="submit" className="button account-update" disabled={loading}>Update password</button>
        </form>
      </div>
    </section>
  )
}
