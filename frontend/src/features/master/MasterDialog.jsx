// =========================
// TAMBAH / UBAH NAMA / GABUNG / HAPUS satu nilai Master
// vItem = { sLabel, sPath, sName?, nUsed? }. sName kosong = tambah baru.
// =========================
import { useState } from 'react'
import { apiDelete, apiPost, apiPut } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function MasterDialog({ vItem, onSaved, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sName, setName] = useState(vItem.sName ?? '')
  const [bMerge, setMerge] = useState(false) // nama sudah ada: tawarkan gabung
  const bNew = !vItem.sName

  const done = (pWork, pText) =>
    run(
      async () => {
        onSaved(await pWork())
        toast(t(pText))
        onClose()
      },
      (vErr) => setMerge(Boolean(vErr.aData?.CanMerge)),
    )
  const save = () => done(() => (bNew ? apiPost(vItem.sPath, { ...vItem.vBody, name: sName }) : apiPut(vItem.sPath, { name: sName, merge: bMerge })), bMerge ? 'merged' : 'saved')

  return (
    <Modal
      sTitle={t(bNew ? 'masterAdd' : 'masterEdit', { name: vItem.sLabel })}
      onClose={onClose}
      onSubmit={save}
      vFoot={
        <>
          {!bNew && (
            <Button sKind="danger" className="mr-auto" disabled={bBusy || vItem.nUsed > 0} title={vItem.nUsed > 0 ? t('masterUsed') : undefined} onClick={() => done(() => apiDelete(vItem.sPath), 'masterDeleted')}>
              {t('delete')}
            </Button>
          )}
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!sName.trim() || sName.trim() === vItem.sName}>
            {t(bMerge ? 'merge' : 'save')}
          </Button>
        </>
      }
    >
      {vItem.sUnder && <p className="text-muted">{t('masterUnder', { name: vItem.sUnder })}</p>}
      <Field
        sLabel={vItem.sLabel}
        maxLength={80}
        value={sName}
        onChange={(e) => {
          setName(e.target.value)
          setMerge(false)
        }}
      />
      {!bNew && vItem.nUsed > 0 && <p className="text-muted">{t('masterAffects', { n: vItem.nUsed })}</p>}
      <Notice>{sError}</Notice>
      {bMerge && <Notice sType="info">{t('mergeHint', { from: vItem.sName, to: sName.trim() })}</Notice>}
    </Modal>
  )
}
