// =========================
// AKUN SAYA (ikon pengaturan, semua user): alias di field PIC, dan ganti password
// =========================
import { useEffect, useState } from 'react'
import { apiFetch, apiPut } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import Modal from '../../shared/Modal.jsx'
import { isPasswordValid } from '../../shared/passwordPolicy.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice, PasswordRules } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { picName } from '../users/access.js'
import AliasForm from '../users/AliasForm.jsx'

function MyAlias({ vUser }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run, runLoad } = useAction()
  const [vNow, setNow] = useState(null) // { Alias, Team }
  const [sText, setText] = useState('')
  const [bFix, setFix] = useState(true)

  useEffect(() => {
    runLoad(async () => {
      const v = await apiFetch('/auth/alias')
      setNow(v)
      setText(v.Alias)
    })
  }, [runLoad])

  if (!vNow) return <Notice>{sError}</Notice>
  const sBefore = picName({ ...vUser, Alias: vNow.Alias }, vNow.Team)
  const sAfter = picName({ ...vUser, Alias: sText.trim() }, vNow.Team)
  const save = () =>
    run(async () => {
      await apiPut('/auth/alias', { text: sText.trim(), fix: bFix })
      setNow({ ...vNow, Alias: sText.trim() })
      toast(t('saved'))
    })
  return (
    <section className="grid gap-3 border-b border-line pb-5">
      <AliasForm {...{ sText, setText, bFix, setFix, sBefore, sAfter }} />
      <Notice>{sError}</Notice>
      <Button className="justify-self-start" bBusy={bBusy} disabled={sBefore === sAfter} onClick={save}>
        {t('aliasSave')}
      </Button>
    </section>
  )
}

export default function AccountDialog({ onClose }) {
  const { t } = usePrefs()
  const { vUser, apply } = useAuth()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sOld, setOld] = useState('')
  const [sNew, setNew] = useState('')

  const submit = () =>
    run(async () => {
      apply(await apiPut('/auth/password', { oldPassword: sOld, newPassword: sNew }))
      toast(t('passwordChanged'))
      onClose()
    })

  return (
    <Modal
      sTitle={t('account')}
      onClose={onClose}
      onSubmit={submit}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!sOld || !isPasswordValid(sNew)}>
            {t('changePassword')}
          </Button>
        </>
      }
    >
      <p>
        <b>{vUser?.DisplayName}</b>
        <br />
        <span className="text-muted">
          {vUser?.Username}, {vUser?.Email}
        </span>
      </p>
      <MyAlias vUser={vUser} />
      <Field sLabel={t('oldPassword')} type="password" autoComplete="current-password" value={sOld} onChange={(e) => setOld(e.target.value)} />
      <Field sLabel={t('newPassword')} sHint={t('changePasswordHint')} type="password" autoComplete="new-password" maxLength={64} value={sNew} onChange={(e) => setNew(e.target.value)} />
      <PasswordRules sPassword={sNew} />
      <Notice>{sError}</Notice>
    </Modal>
  )
}
