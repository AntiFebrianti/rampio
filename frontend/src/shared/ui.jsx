// =========================
// KOMPONEN DASAR: tombol, pesan, isian, pilihan bahasa, aturan password
// =========================
import { useId, useState } from 'react'
import Icon from './Icon.jsx'
import { passwordChecks } from './passwordPolicy.js'
import { usePrefs } from './PrefsContext.jsx'

export function Button({ sKind = 'primary', bBusy, bSmall, children, className = '', type = 'button', ...vProps }) {
  const { t } = usePrefs()
  return (
    <button type={type} {...vProps} disabled={bBusy || vProps.disabled} className={`btn btn-${sKind} ${bSmall ? 'btn-small' : ''} ${className}`}>
      {bBusy ? t('wait') : children}
    </button>
  )
}

export function IconButton({ sIcon, sLabel, ...vProps }) {
  return (
    <button type="button" aria-label={sLabel} title={sLabel} {...vProps} className="btn btn-icon">
      <Icon sName={sIcon} />
    </button>
  )
}

export function Notice({ sType = 'error', children }) {
  if (!children) return null
  return (
    <p role={sType === 'error' ? 'alert' : 'status'} className={`notice notice-${sType}`}>
      {children}
    </p>
  )
}

export function Field({ sLabel, sHint, type = 'text', ...vProps }) {
  const { t } = usePrefs()
  const sId = useId()
  const [bShow, setShow] = useState(false)
  const bPassword = type === 'password'
  return (
    <div className="field">
      <label htmlFor={sId}>{sLabel}</label>
      <div className="field-box">
        <input
          {...vProps}
          id={sId}
          type={bPassword && bShow ? 'text' : type}
          aria-describedby={sHint ? `${sId}h` : undefined}
          className={`field-input ${bPassword ? 'has-eye' : ''}`}
        />
        {bPassword && (
          <button type="button" onClick={() => setShow((b) => !b)} aria-label={t(bShow ? 'hidePw' : 'showPw')} className="field-eye">
            <Icon sName={bShow ? 'eye-off' : 'eye'} />
          </button>
        )}
      </div>
      {sHint && (
        <p id={`${sId}h`} className="field-hint">
          {sHint}
        </p>
      )}
    </div>
  )
}

export function Select({ sLabel, sHint, children, ...vProps }) {
  const sId = useId()
  return (
    <div className="field">
      <label htmlFor={sId}>{sLabel}</label>
      <select {...vProps} id={sId} aria-describedby={sHint ? `${sId}h` : undefined} className="field-input">
        {children}
      </select>
      {sHint && (
        <p id={`${sId}h`} className="field-hint">
          {sHint}
        </p>
      )}
    </div>
  )
}

export function PasswordRules({ sPassword }) {
  const { t } = usePrefs()
  return (
    <ul className="rules">
      {Object.entries(passwordChecks(sPassword)).map(([sKey, bOk]) => (
        <li key={sKey} className={bOk ? 'ok' : ''}>
          <Icon sName={bOk ? 'check' : 'clock'} />
          {t(sKey)}
        </li>
      ))}
    </ul>
  )
}
