// =========================
// MASUK: username atau email + password
// =========================
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { apiPost } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import AuthLayout from '../../shared/AuthLayout.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function LoginPage() {
  const { t } = usePrefs()
  const { apply } = useAuth()
  const { bBusy, sError, run } = useAction()
  const [sIdentity, setIdentity] = useState('')
  const [sPassword, setPassword] = useState('')

  function submit(e) {
    e.preventDefault()
    run(
      async () => apply(await apiPost('/auth/login', { identity: sIdentity, password: sPassword })),
      () => setPassword(''),
    )
  }

  return (
    <AuthLayout sTitle={t('signIn')}>
      <form onSubmit={submit} className="grid gap-4">
        <Field sLabel={t('identity')} autoComplete="username" autoCapitalize="none" spellCheck={false} value={sIdentity} onChange={(e) => setIdentity(e.target.value)} required />
        <Field sLabel={t('password')} type="password" autoComplete="current-password" value={sPassword} onChange={(e) => setPassword(e.target.value)} required />
        <Notice>{sError}</Notice>
        <Button type="submit" bBusy={bBusy}>
          {t('signIn')}
        </Button>
      </form>
      <div className="auth-foot">
        <span>
          {t('noAccount')}{' '}
          <Link to="/register" className="link">
            {t('createAccount')}
          </Link>
        </span>
        <span>{t('forgot')}</span>
      </div>
    </AuthLayout>
  )
}
