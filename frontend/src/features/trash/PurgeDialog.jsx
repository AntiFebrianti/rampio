// =========================
// HAPUS PERMANEN. Lebih dari satu: ketik HAPUS. Satu project: ketik kodenya. Dikerjakan server sedikit demi sedikit, jadi diulang sampai habis.
// =========================
import { useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

const isProject = (v) => v.Key[0] === 'P'

export default function PurgeDialog({ aItems, packs, onDone, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sTyped, setTyped] = useState('')
  const [nLeft, setLeft] = useState(aItems.length)
  const vOnly = aItems.length === 1 ? aItems[0] : null
  const aProjects = aItems.filter(isProject)
  const sWord = !vOnly ? t('trWord') : isProject(vOnly) ? vOnly.Id : ''
  const nPictures = aItems.reduce((n, v) => n + v.Pictures, 0)
  const nRows = aItems.reduce((n, v) => n + v.Rows, 0)
  const sTypes = [...new Set(aItems.map((v) => v.Type))].map((s) => `${aItems.filter((v) => v.Type === s).length} ${s}`).join(', ')

  const submit = () =>
    run(async () => {
      let nRest = aItems.length
      const done = (n) => {
        nRest -= n
        setLeft(nRest)
      }
      try {
        for (const { iProject, aKeys } of packs(aItems.filter((v) => !isProject(v)))) {
          for (let a = aKeys; a.length; ) {
            const v = await apiPost(`/projects/${iProject}/trash/purge`, { keys: a })
            done(v.Done)
            a = v.Left
          }
        }
        for (const v of aProjects) {
          while (!(await apiPost(`/projects/trash/${v.ProjectId}/purge`, { code: v.Id })).Done);
          done(1)
        }
      } catch (e) {
        await onDone(true) // yang terhenti di tengah tampil sebagai "belum selesai"
        throw e
      }
      toast(t('trPurged', { n: aItems.length }))
      onClose()
      await onDone(true)
    })
  const close = () => !bBusy && onClose()

  return (
    <Modal
      sTitle={vOnly ? t('trashTitle', { name: vOnly.Id }) : t('trAsk', { n: aItems.length })}
      onClose={close}
      onSubmit={submit}
      vFoot={
        <>
          <Button sKind="plain" disabled={bBusy} onClick={close}>
            {t('cancel')}
          </Button>
          <Button type="submit" sKind="danger" bBusy={bBusy} disabled={Boolean(sWord) && sTyped.trim().toUpperCase() !== sWord}>
            {t('trashPurge')}
          </Button>
        </>
      }
    >
      <p>
        {vOnly ? <b className="wrap-anywhere">{vOnly.Title}</b> : <b>{sTypes}</b>}
        {nRows > 0 && `, ${t('trRows', { n: nRows })}`}
        {nPictures > 0 && `, ${t('trPictures', { n: nPictures })}`}
      </p>
      <p>{t(aProjects.length ? 'trWhatProject' : 'trWhat')}</p>
      <p className="text-muted">{t(aProjects.length === aItems.length ? 'trashBackup' : 'trBackup')}</p>
      {sWord && <Field sLabel={t('typeCode', { code: sWord })} autoComplete="off" maxLength={20} disabled={bBusy} value={sTyped} onChange={(e) => setTyped(e.target.value)} />}
      {bBusy && <Notice sType="info">{t('trBusy', { n: nLeft })}</Notice>}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
