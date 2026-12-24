// Lupa password: Admin diberi tahu lewat loncengnya, lalu mengirim link reset. Jawabannya sama untuk akun yang ada maupun tidak.
import { useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function ForgotPassword({ sStart, onBack }) {
  const { t } = usePrefs()
  const { bBusy, sError, run } = useAction()
  const [sIdentity, setIdentity] = useState(sStart)
  const [bSent, setSent] = useState(false)

  function submit(e) {
    e.preventDefault()
    run(async () => {
      await apiPost('/auth/forgot', { identity: sIdentity })
      setSent(true)
    })
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      {bSent ? (
        <Notice sType="ok">{t('fgSent')}</Notice>
      ) : (
        <>
          <p className="text-muted">{t('fgHint')}</p>
          <Field sLabel={t('identity')} autoComplete="username" autoCapitalize="none" spellCheck={false} value={sIdentity} onChange={(e) => setIdentity(e.target.value)} required />
          <Notice>{sError}</Notice>
          <Button type="submit" bBusy={bBusy}>
            {t('fgSend')}
          </Button>
        </>
      )}
      <button type="button" className="link justify-self-start" onClick={onBack}>
        {t('fgBack')}
      </button>
    </form>
  )
}
