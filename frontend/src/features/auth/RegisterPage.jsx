// =========================
// DAFTAR AKUN. Akun baru menunggu persetujuan Admin.
// =========================
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { apiPost } from '../../shared/api.service.js'
import AuthLayout from '../../shared/AuthLayout.jsx'
import { isPasswordValid } from '../../shared/passwordPolicy.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Field, Notice, PasswordRules } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function RegisterPage() {
  const { t } = usePrefs()
  const { bBusy, sError, run } = useAction()
  const [bDone, setDone] = useState(false)
  const [vForm, setForm] = useState({ displayName: '', username: '', email: '', password: '' })
  const bind = (sKey) => ({ value: vForm[sKey], onChange: (e) => setForm({ ...vForm, [sKey]: e.target.value }), required: true })

  function submit(e) {
    e.preventDefault()
    run(async () => {
      await apiPost('/auth/register', vForm)
      setDone(true)
    })
  }

  if (bDone)
    return (
      <AuthLayout sTitle={t('registered')}>
        <Notice sType="ok">{t('registeredBody')}</Notice>
        <Link to="/" className="link">
          {t('backSignIn')}
        </Link>
      </AuthLayout>
    )

  return (
    <AuthLayout sTitle={t('register')}>
      <form onSubmit={submit} className="grid gap-4">
        <p className="text-muted">{t('registerHint')}</p>
        <Field sLabel={t('name')} autoComplete="name" maxLength={50} {...bind('displayName')} />
        <Field sLabel={t('username')} sHint={t('usernameHint')} autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={30} {...bind('username')} />
        <Field sLabel={t('email')} type="email" autoComplete="email" maxLength={150} {...bind('email')} />
        <Field sLabel={t('password')} type="password" autoComplete="new-password" maxLength={64} {...bind('password')} />
        <PasswordRules sPassword={vForm.password} />
        <Notice>{sError}</Notice>
        <Button type="submit" bBusy={bBusy} disabled={!isPasswordValid(vForm.password)}>
          {t('createAccount')}
        </Button>
      </form>
      <div className="auth-foot">
        <span>
          {t('haveAccount')}{' '}
          <Link to="/" className="link">
            {t('signIn')}
          </Link>
        </span>
      </div>
    </AuthLayout>
  )
}
