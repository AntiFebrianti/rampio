// =========================
// REPORT untuk client: dilihat lewat share screen, atau diunduh sebagai PDF dan PPT. Hanya untuk tim, tidak ada di link client.
// Jenisnya ada di alamat (?type=WEEKLY), jadi bisa ditandai di browser.
// =========================
import { useCallback, useEffect, useState } from 'react'
import { Link, useOutletContext, useSearchParams } from 'react-router-dom'
import { apiFetch } from '../../shared/api.service.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useSticky } from '../../shared/sticky.js'
import { Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { aTYPES } from './period.js'
import PeriodPage from './PeriodPage.jsx'
import SentReports from './SentReports.jsx'
import TimelineReport from './TimelineReport.jsx'

const vTABS = { TIMELINE: 'Timeline', DAILY: 'Daily', WEEKLY: 'Weekly', MONTHLY: 'Monthly', YEARLY: 'Yearly', CUSTOM: 'Custom', SENT: 'Sent' }

export default function ReportPage() {
  const { t } = usePrefs()
  const { vProject } = useOutletContext()
  const { sError, runLoad } = useAction()
  const [vParams, setParams] = useSearchParams()
  const [sSaved, setSaved] = useSticky('type', 'WEEKLY') // dibuka lewat menu: jenis yang terakhir dilihat
  const sType = vTABS[vParams.get('type')] ? vParams.get('type') : sSaved
  useEffect(() => setSaved(sType), [sType, setSaved])
  const [vInfo, setInfo] = useState(null) // hari meeting, gambar, dan yang sudah terkirim
  const sPath = `/projects/${vProject.ProjectId}/reports`
  const load = useCallback(() => runLoad(async () => setInfo(await apiFetch(sPath))), [runLoad, sPath])
  useEffect(() => {
    load()
  }, [load])

  return (
    <main className="page is-full">
      <div className="page-head">
        <div className="min-w-0">
          <h1 className="page-title">Report</h1>
          <p className="text-muted">{t('reportHint')}</p>
        </div>
        {vProject.Access === 'MANAGE' && vInfo && (
          <div className="page-actions">
            <Link className="btn btn-plain" to={`/p/${vProject.Code}/properties/report`}>
              <Icon sName="gear" />
              {t('repSettings')}
            </Link>
          </div>
        )}
      </div>
      <div className="report-tabs" role="group" aria-label={t('repType')}>
        {Object.entries(vTABS).map(([s, sName]) => (
          <button key={s} type="button" aria-pressed={sType === s} onClick={() => setParams({ type: s }, { replace: true })}>
            {s === 'SENT' ? t('repSentTab') : sName}
            {s === 'SENT' && vInfo?.Sent.length > 0 && ` (${vInfo.Sent.length})`}
          </button>
        ))}
      </div>
      <Notice>{sError}</Notice>
      {sType === 'TIMELINE' && <TimelineReport />}
      {sType !== 'TIMELINE' && !vInfo && !sError && <p className="text-muted">{t('loading')}</p>}
      {aTYPES.includes(sType) && vInfo && <PeriodPage key={sType} {...{ sType, sPath, vInfo, setInfo }} />}
      {sType === 'SENT' && vInfo && <SentReports {...{ sPath, vInfo }} />}
    </main>
  )
}
