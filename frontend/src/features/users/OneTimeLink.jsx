// Link sekali pakai buatan Admin (reset password, undangan mendaftar), lalu dikirim sendiri lewat chat atau email
import { useState } from 'react'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

// onCreate membalas alamat lengkapnya. sHint tampil sebelum link dibuat, sSend sesudahnya.
export default function OneTimeLink({ sTitle, sHint, sSend, sCreate, onCreate, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sUrl, setUrl] = useState('')

  async function copy() {
    try {
      await navigator.clipboard.writeText(sUrl)
      toast(t('oneCopied'))
    } catch {
      toast(t('oneCopySelf'), 'warn') // browser menolak menyalin; alamatnya terlihat dan bisa disalin sendiri
    }
  }

  return (
    <Modal
      sTitle={sTitle}
      onClose={onClose}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t(sUrl ? 'close' : 'cancel')}
          </Button>
          <Button bBusy={bBusy} onClick={sUrl ? copy : () => run(async () => setUrl(await onCreate()))}>
            {sUrl ? t('linkCopy') : sCreate}
          </Button>
        </>
      }
    >
      <p>{sUrl ? sSend : sHint}</p>
      {sUrl && <Field sLabel="Link" readOnly value={sUrl} onFocus={(e) => e.target.select()} />}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
