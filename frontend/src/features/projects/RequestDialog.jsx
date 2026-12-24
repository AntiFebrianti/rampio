// Admin memeriksa pengajuan project: setujui sambil memberi akses ke pengajunya, atau tolak dengan alasan
import { useId, useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { aACCESS } from '../users/access.js'

export default function RequestDialog({ v, onDone, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const sId = useId()
  const { bBusy, sError, setError, run } = useAction()
  const [sAccess, setAccess] = useState('MANAGE')
  const [sReason, setReason] = useState(null) // null = sedang memeriksa, teks = sedang menolak
  const bReject = sReason !== null

  const send = () =>
    run(async () => {
      if (bReject) await apiPost(`/projects/requests/${v.RequestId}/reject`, { reason: sReason })
      else await apiPost(`/projects/requests/${v.RequestId}/approve`, { access: sAccess })
      toast(t(bReject ? 'rqDoneNo' : 'rqDoneYes', { name: v.Name }))
      onClose()
      onDone()
    })
  const turn = (s) => {
    setError('')
    setReason(s)
  }

  return (
    <Modal
      sTitle={t(bReject ? 'rqRejectTitle' : 'rqReviewTitle')}
      onClose={onClose}
      onSubmit={send}
      vFoot={
        <>
          <Button sKind={bReject ? 'plain' : 'danger'} disabled={bBusy} onClick={() => turn(bReject ? null : '')}>
            {t(bReject ? 'rqBack' : 'reject')}
          </Button>
          <Button type="submit" sKind={bReject ? 'danger' : 'primary'} bBusy={bBusy} disabled={bReject && !sReason.trim()}>
            {t(bReject ? 'reject' : 'approve')}
          </Button>
        </>
      }
    >
      <dl className="request-info">
        {[[t('projectName'), v.Name], [t('projectCode'), v.Code], [t('category'), v.Category?.Name ?? t('catNone')], [t('firstLogs'), v.Logs.join(', ').replace('UAT_INT', 'UAT Internal').replace('UAT_EXT', 'UAT External') || '-'], [t('rqBy'), `${v.By}, ${formatDateTime(v.At)}`]].map(([s, sValue]) => (
          <div key={s}>
            <dt>{s}</dt>
            <dd>{sValue}</dd>
          </div>
        ))}
      </dl>
      {bReject ? (
        <div className="field">
          <label htmlFor={sId}>{t('rqReason')}</label>
          <textarea id={sId} className="field-input" rows={3} maxLength={300} autoFocus value={sReason} onChange={(e) => setReason(e.target.value)} />
          <p className="field-hint">{t('rqReasonHint')}</p>
        </div>
      ) : (
        <Select sLabel={t('rqAccess', { name: v.By })} sHint={t('rqAccessHint')} value={sAccess} onChange={(e) => setAccess(e.target.value)}>
          {aACCESS.map(([s, sText]) => (
            <option key={s} value={s}>
              {sText}
            </option>
          ))}
        </Select>
      )}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
