// =========================
// ALIAS SEORANG USER, atau LABEL TIM untuk semua anggota. Keduanya menentukan tulisan di field PIC: AS (TOP).
// =========================
import { useState } from 'react'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { picName } from './access.js'
import AliasForm from './AliasForm.jsx'

// vUser kosong = label tim. onSave(teks, ikut mengganti data lama)
export default function NameDialog({ vUser, vSample, sTeam, onSave, onClose }) {
  const { t } = usePrefs()
  const { bBusy, sError, run } = useAction()
  const [sText, setText] = useState(vUser ? vUser.Alias : sTeam)
  const [bFix, setFix] = useState(true)
  const sNew = sText.trim()
  const vWho = vUser ?? vSample
  const sBefore = picName(vWho, sTeam)
  const sAfter = vUser ? picName({ ...vUser, Alias: sNew }, sTeam) : picName(vWho, sNew)

  return (
    <Modal
      sTitle={vUser ? t('aliasOf', { name: vUser.DisplayName }) : t('teamLabel')}
      onClose={onClose}
      onSubmit={() =>
        run(async () => {
          await onSave(sNew, bFix)
          onClose()
        })
      }
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={sBefore === sAfter}>
            {t('save')}
          </Button>
        </>
      }
    >
      <AliasForm bTeam={!vUser} {...{ sText, setText, bFix, setFix, sBefore, sAfter }} />
      <Notice>{sError}</Notice>
    </Modal>
  )
}
