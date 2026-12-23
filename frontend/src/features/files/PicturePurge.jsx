// Menghapus semua gambar sebuah project atau log. Permanen, jadi kode project harus diketik dulu.
import { useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

const nBATCH = 10

export default function PicturePurge({ vProject, vList, logName, onList, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sLog, setLog] = useState('')
  const [sCode, setCode] = useState('')
  const [nLeft, setLeft] = useState(0)
  const aPick = vList.Files.filter((v) => !sLog || v.Log === sLog)
  const nUnsaved = aPick.filter((v) => v.FileId > vList.LastId).length

  const purge = () =>
    run(async () => {
      const aIds = aPick.map((v) => v.FileId)
      let vNew = vList
      try {
        for (let i = 0; i < aIds.length; i += nBATCH) {
          setLeft(aIds.length - i)
          vNew = await apiPost(`/projects/${vProject.ProjectId}/files-purge`, { ids: aIds.slice(i, i + nBATCH) })
        }
      } catch (e) {
        onList(vNew) // yang sudah terhapus tidak ditampilkan lagi
        throw e
      }
      toast(t('purgeDone', { n: aIds.length }))
      onClose()
      onList(vNew)
    })

  return (
    <Modal
      sTitle={t('purgeTitle')}
      onClose={() => !bBusy && onClose()}
      vFoot={
        <>
          <Button sKind="plain" disabled={bBusy} onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button sKind="danger" disabled={bBusy || !aPick.length || sCode.trim().toUpperCase() !== vProject.Code} onClick={purge}>
            {bBusy ? t('purgeLeft', { n: nLeft }) : t('purgeGet', { n: aPick.length })}
          </Button>
        </>
      }
    >
      <p>{t('purgeHint')}</p>
      <Notice>{nUnsaved > 0 && t('purgeUnsaved', { n: nUnsaved })}</Notice>
      <Select sLabel={t('zipLog')} value={sLog} disabled={bBusy} onChange={(e) => setLog(e.target.value)}>
        <option value="">{t('zipEvery')}</option>
        {[...new Set(vList.Files.map((v) => v.Log))].map((s) => (
          <option key={s} value={s}>
            {logName(s)}
          </option>
        ))}
      </Select>
      <Field sLabel={t('purgeType', { code: vProject.Code })} value={sCode} disabled={bBusy} autoComplete="off" onChange={(e) => setCode(e.target.value)} />
      <Notice>{sError}</Notice>
    </Modal>
  )
}
