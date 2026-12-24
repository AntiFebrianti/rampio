// Pemberitahuan yang sama di semua jenis report
import { Link, useOutletContext } from 'react-router-dom'
import { usePrefs } from '../../shared/PrefsContext.jsx'

export function NoPlan({ vPlan }) {
  const { t } = usePrefs()
  const { vProject } = useOutletContext()
  return (
    <div className="card empty">
      <b>{t(vPlan.Settings ? 'noPhase' : 'planNone')}</b>
      <span className="text-muted">{t('reportEmpty')}</span>
      <Link className="btn btn-primary" to={`/p/${vProject.Code}/timeline`}>
        {t('openTimeline')}
      </Link>
    </div>
  )
}

// SIT / UAT yang sudah lewat tetapi belum dikonfirmasi: persennya masih dari log, padahal client menganggapnya selesai
export function LateNotice({ vPlan }) {
  const { t } = usePrefs()
  const { vProject } = useOutletContext()
  const aLate = vPlan.Phases.filter((p) => p.Mode === 'LOG' && p.Status === 'LATE')
  if (!aLate.length) return null
  return (
    <p className="notice notice-warn">
      {t('reportLate', { names: aLate.map((p) => `${p.Name} ${p.Progress}%`).join(', ') })}{' '}
      <Link to={`/p/${vProject.Code}/timeline`} className="link">
        {t('openTimeline')}
      </Link>
    </p>
  )
}
