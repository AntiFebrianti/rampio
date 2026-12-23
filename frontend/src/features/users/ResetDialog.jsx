// Admin membuat link reset password untuk seorang user, lalu mengirimkannya sendiri lewat chat atau email
import { useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function ResetDialog({ vUser, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sUrl, setUrl] = useState('')

  const create = () => run(async () => setUrl(`${location.origin}/reset/${(await apiPost(`/users/${vUser.UserId}/reset-link`)).Key}`))
  async function copy() {
    try {
      await navigator.clipboard.writeText(sUrl)
      toast(t('resetCopied'))
    } catch {
      toast(t('resetCopySelf')) // browser menolak menyalin; alamatnya terlihat dan bisa disalin sendiri
    }
  }

  return (
    <Modal
      sTitle={t('resetFor', { name: vUser.DisplayName })}
      onClose={onClose}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t(sUrl ? 'close' : 'cancel')}
          </Button>
          <Button bBusy={bBusy} onClick={sUrl ? copy : create}>
            {t(sUrl ? 'linkCopy' : 'resetCreate')}
          </Button>
        </>
      }
    >
      <p>{t(sUrl ? 'resetSend' : 'resetHint')}</p>
      {sUrl && <Field sLabel="Link" readOnly value={sUrl} onFocus={(e) => e.target.select()} />}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
