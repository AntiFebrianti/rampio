// Menghapus History lama sendiri (Admin): pilih tanggal, lihat jumlahnya, lalu setujui. Yang mulai tanggal itu tetap ada.
import { useEffect, useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function ClearHistory({ iProject, onDone, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const { sError: sCount, runLoad } = useAction()
  const [sDay, setDay] = useState('')
  const [vFound, setFound] = useState(null) // { sDay, nCount }
  const sPath = `/projects/${iProject}/edits/clear`
  const nCount = vFound?.sDay === sDay ? vFound.nCount : null

  useEffect(() => {
    if (!sDay) return
    const iTimer = setTimeout(() => runLoad(async () => {
      const v = await apiPost(sPath, { before: sDay })
      setFound({ sDay, nCount: v.Count })
    }), 300)
    return () => clearTimeout(iTimer)
  }, [sDay, sPath, runLoad])

  const remove = () =>
    run(async () => {
      const v = await apiPost(sPath, { before: sDay, confirm: true })
      toast(t('hcDone', { n: v.Count }))
      onDone()
    })

  return (
    <Modal
      sTitle={t('hcTitle')}
      onClose={onClose}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button sKind="danger" bBusy={bBusy} disabled={!nCount} onClick={remove}>
            {nCount ? t('hcButton', { n: nCount }) : t('delete')}
          </Button>
        </>
      }
    >
      <p>{t('hcHint')}</p>
      <Field sLabel={t('hcBefore')} sHint={t('hcBeforeHint')} type="date" value={sDay} onChange={(e) => setDay(e.target.value)} />
      {sDay && nCount !== null && <Notice sType={nCount ? 'warn' : 'info'}>{t(nCount ? 'hcWarn' : 'hcNone', { n: nCount })}</Notice>}
      <Notice>{sError || sCount}</Notice>
    </Modal>
  )
}
