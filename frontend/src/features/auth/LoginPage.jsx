// =========================
// MASUK: username atau email + password
// =========================
import { useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import AuthLayout from '../../shared/AuthLayout.jsx'
import { markActive } from '../../shared/idle.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import ForgotPassword from './ForgotPassword.jsx'

export default function LoginPage() {
  const { t } = usePrefs()
  const { apply, vAuth } = useAuth()
  const { bBusy, sError, run } = useAction(true)
  const [sIdentity, setIdentity] = useState('')
  const [sPassword, setPassword] = useState('')
  const [bForgot, setForgot] = useState(false)

  function submit(e) {
    e.preventDefault()
    run(
      async () => {
        markActive()
        apply(await apiPost('/auth/login', { identity: sIdentity, password: sPassword }))
      },
      () => setPassword(''),
    )
  }

  if (bForgot)
    return (
      <AuthLayout sTitle={t('fgTitle')}>
        <ForgotPassword sStart={sIdentity} onBack={() => setForgot(false)} />
      </AuthLayout>
    )

  return (
    <AuthLayout sTitle={t('signIn')}>
      {vAuth?.Idle && <Notice sType="info">{t('idleOut')}</Notice>}
      <form onSubmit={submit} className="grid gap-4">
        <Field sLabel={t('identity')} autoComplete="username" autoCapitalize="none" spellCheck={false} value={sIdentity} onChange={(e) => setIdentity(e.target.value)} required />
        <Field sLabel={t('password')} type="password" autoComplete="current-password" value={sPassword} onChange={(e) => setPassword(e.target.value)} required />
        <Notice>{sError}</Notice>
        <Button type="submit" bBusy={bBusy}>
          {t('signIn')}
        </Button>
      </form>
      <div className="auth-foot">
        <button type="button" className="link" onClick={() => setForgot(true)}>
          {t('fgTitle')}?
        </button>
      </div>
    </AuthLayout>
  )
}
