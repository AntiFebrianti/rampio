// Halaman dari link reset buatan Admin (/reset/kunci): user menentukan password barunya sendiri. Link hanya bisa dipakai sekali.
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { apiPost } from '../../shared/api.service.js'
import AuthLayout from '../../shared/AuthLayout.jsx'
import { isPasswordValid } from '../../shared/passwordPolicy.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Field, Notice, PasswordRules } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function ResetPage() {
  const { t } = usePrefs()
  const { sKey } = useParams()
  const { bBusy, sError, run } = useAction(true)
  const { sError: sBad, runLoad } = useAction()
  const [sUser, setUser] = useState('')
  const [sPassword, setPassword] = useState('')
  const [bDone, setDone] = useState(false)

  useEffect(() => {
    runLoad(async () => setUser((await apiPost('/auth/reset/check', { key: sKey })).Username))
  }, [runLoad, sKey])

  function submit(e) {
    e.preventDefault()
    run(async () => {
      await apiPost('/auth/reset', { key: sKey, password: sPassword })
      setDone(true)
    })
  }

  return (
    <AuthLayout sTitle={t('resetTitle')}>
      <Notice>{sBad}</Notice>
      {bDone && <Notice sType="ok">{t('resetDone')}</Notice>}
      {sUser && !bDone && (
        <form onSubmit={submit} className="grid gap-4">
          <Field sLabel={t('username')} autoComplete="username" value={sUser} readOnly />
          <Field sLabel={t('newPassword')} type="password" autoComplete="new-password" maxLength={64} autoFocus value={sPassword} onChange={(e) => setPassword(e.target.value)} required />
          <PasswordRules sPassword={sPassword} />
          <Notice>{sError}</Notice>
          <Button type="submit" bBusy={bBusy} disabled={!isPasswordValid(sPassword)}>
            {t('resetSave')}
          </Button>
        </form>
      )}
      {(sBad || bDone) && (
        <Link to="/" className="link">
          {t('backSignIn')}
        </Link>
      )}
    </AuthLayout>
  )
}
