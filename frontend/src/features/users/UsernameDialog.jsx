// Admin mengganti username seseorang, dan melihat riwayatnya. Tidak mengurangi jatah 3 kali milik user itu.
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function UsernameDialog({ vUser, onSave, onClose }) {
  const { t } = usePrefs()
  const { bBusy, sError, run } = useAction()
  const { sError: sLoad, runLoad } = useAction()
  const [sText, setText] = useState(vUser.Username)
  const [vPast, setPast] = useState(null) // { Left, Max, Rows }
  const sNew = sText.trim().toLowerCase()
  useEffect(() => {
    runLoad(async () => setPast(await apiFetch(`/users/${vUser.UserId}/username`)))
  }, [runLoad, vUser.UserId])

  return (
    <Modal
      sTitle={t('unChange')}
      onClose={onClose}
      onSubmit={() =>
        run(async () => {
          await onSave(vUser, sNew)
          onClose()
        })
      }
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={sNew.length < 3 || sNew === vUser.Username}>
            {t('save')}
          </Button>
        </>
      }
    >
      <p>
        <b>{vUser.DisplayName}</b>
        <span className="block break-all text-muted">{vUser.Email}</span>
      </p>
      <Field sLabel="Username" sHint={t('unAdminHint', { name: vUser.DisplayName })} maxLength={30} autoComplete="off" autoCapitalize="none" spellCheck={false} value={sText} onChange={(e) => setText(e.target.value)} />
      <Notice>{sError || sLoad}</Notice>
      <section className="grid gap-2">
        <b>{t('unHistory')}</b>
        {vPast && <span className="text-muted">{t('unUsed', { n: vPast.Max - vPast.Left, max: vPast.Max })}</span>}
        {vPast?.Rows.map((v) => (
          <p key={v.Time} className="username-row">
            <span className="break-all">
              {v.Old} → <b>{v.New}</b>
            </span>
            <span className="text-muted">
              {formatDateTime(v.Time)}, {v.By} {v.Count > 0 && t('unCount', { n: v.Count, max: vPast.Max })}
            </span>
          </p>
        ))}
      </section>
    </Modal>
  )
}
