// Kotak di tempat notifikasi: gambar yang sedang dikirim, dan yang gagal beserta tombol coba lagi
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button } from '../../shared/ui.jsx'
import { dropJob, retryJob, useOutbox } from './outbox.js'

export default function Outbox() {
  const { t } = usePrefs()
  const aJobs = useOutbox()
  if (!aJobs.length) return null
  return (
    <div className="outbox" role="status">
      {aJobs.map((v) =>
        v.bBusy ? (
          <p key={v.iJob}>{t('outSending', { id: v.sId, a: v.nTotal - v.aPics.length, b: v.nTotal })}</p>
        ) : (
          <div key={v.iJob} className="grid gap-2">
            <p className="text-danger">{t('outFailed', { id: v.sId, n: v.aPics.length, error: v.sError })}</p>
            <div className="flex gap-2">
              <Button bSmall onClick={() => retryJob(v.iJob)}>
                {t('retry')}
              </Button>
              <Button bSmall sKind="plain" onClick={() => dropJob(v.iJob)}>
                {t('outDrop')}
              </Button>
            </div>
          </div>
        ),
      )}
    </div>
  )
}
