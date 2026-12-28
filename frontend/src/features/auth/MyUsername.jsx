// Mengganti username sendiri: paling banyak 3 kali, dengan password. Setelah itu lewat Admin.
import { useState } from 'react'
import { apiPut } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function MyUsername() {
  const { t } = usePrefs()
  const { vUser, apply } = useAuth()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sText, setText] = useState(vUser.Username)
  const [sPassword, setPassword] = useState('')
  const nLeft = vUser.RenamesLeft
  const sNew = sText.trim().toLowerCase()
  const bChanged = sNew !== vUser.Username

  const save = () =>
    run(async () => {
      const vNew = await apiPut('/auth/username', { username: sNew, password: sPassword })
      apply(vNew)
      setText(vNew.User.Username)
      setPassword('')
      toast(t('savedWhat', { what: `Username ${vNew.User.Username}` }))
    })

  return (
    <section className="account-part">
      <Field sLabel="Username" sHint={nLeft ? t('unLeft', { n: nLeft }) : undefined} maxLength={30} autoComplete="off" autoCapitalize="none" spellCheck={false} disabled={!nLeft} value={sText} onChange={(e) => setText(e.target.value)} />
      {!nLeft && <Notice sType="info">{t('unNone')}</Notice>}
      {nLeft > 0 && bChanged && (
        <>
          <Field sLabel={t('unPassword')} sHint={t('unPasswordHint')} type="password" autoComplete="current-password" value={sPassword} onChange={(e) => setPassword(e.target.value)} />
          <Notice>{sError}</Notice>
          <Button className="justify-self-start" bBusy={bBusy} disabled={!sPassword || sNew.length < 3} onClick={save}>
            {t('unChange')}
          </Button>
        </>
      )}
    </section>
  )
}
