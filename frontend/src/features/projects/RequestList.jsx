// =========================
// PENGAJUAN PROJECT di atas halaman Projects. Kartunya belum bisa dibuka sampai disetujui Admin.
// Pengaju: memperbaiki atau membatalkan. Admin: memeriksa (RequestDialog.jsx).
// =========================
import { useState } from 'react'
import { apiDelete } from '../../shared/api.service.js'
import { formatDate } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import ConfirmDialog from '../plan/ConfirmDialog.jsx'

export default function RequestList({ aRequests, bAdmin, onReview, onEdit, onChanged }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [vDrop, setDrop] = useState(null)
  if (!aRequests.length) return null
  return (
    <section className="grid gap-3">
      <h2 className="text-base font-bold">{t(bAdmin ? 'rqTitleAdmin' : 'rqTitle')}</h2>
      <Notice>{sError}</Notice>
      <div className="request-grid">
        {aRequests.map((v) => (
          <article key={v.RequestId} className="request-card">
            <span className="flex items-start gap-2.5">
              <span className="chip chip-gray">{v.Code}</span>
              <b className="min-w-0 break-words">{v.Name}</b>
            </span>
            <span>
              <span className={`chip ${v.State === 'WAIT' ? 'chip-yellow' : 'chip-red'}`}>{t(v.State === 'WAIT' ? 'rqWait' : 'rqRejected')}</span>
            </span>
            {v.Reason && <span className="break-words whitespace-pre-wrap">{t('rqReasonShow', { text: v.Reason })}</span>}
            <span className="text-[13px] text-muted">{[v.Category?.Name ?? t('catNone'), bAdmin ? v.By : null, t('rqCount', { n: v.People.length }), formatDate(v.At)].filter(Boolean).join(' · ')}</span>
            <span className="flex flex-wrap gap-2">
              {bAdmin ? (
                <Button bSmall onClick={() => onReview(v)}>
                  {t('rqReview')}
                </Button>
              ) : (
                <>
                  <Button bSmall sKind="plain" disabled={bBusy} onClick={() => onEdit(v)}>
                    {t(v.State === 'WAIT' ? 'rqEdit' : 'rqAgain')}
                  </Button>
                  <Button bSmall sKind="danger" disabled={bBusy} onClick={() => setDrop(v)}>
                    {t(v.State === 'WAIT' ? 'rqCancel' : 'delete')}
                  </Button>
                </>
              )}
            </span>
          </article>
        ))}
      </div>
      {vDrop && (
        <ConfirmDialog
          sTitle={t('deleteTitle', { id: vDrop.Code })}
          sButton={t('delete')}
          onYes={() =>
            run(async () => {
              onChanged(await apiDelete(`/projects/requests/${vDrop.RequestId}`))
              toast(t('rqCancelled'))
            })
          }
          onClose={() => setDrop(null)}
        >
          <p>{t('rqCancelText', { name: vDrop.Name })}</p>
        </ConfirmDialog>
      )}
    </section>
  )
}
