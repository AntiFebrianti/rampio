// Ringkasan di atas Timeline: kemajuan dibanding rencana, fase sekarang, sisa waktu, aktivitas, dan milestone berikutnya
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { shortDate } from './workdays.js'

export default function PlanCards({ vPlan }) {
  const { t, sLang } = usePrefs()
  const { Summary: v, Settings } = vPlan
  const nGap = v.Progress - v.Planned
  const nLeft = v.DaysLeft
  return (
    <section className="plan-cards">
      <div className="card plan-card">
        <span className="text-muted">Progress</span>
        <b>{v.Progress}%</b>
        <span className="plan-meter" role="img" aria-label={`Progress ${v.Progress}%, ${t('planned', { n: v.Planned })}`}>
          <i style={{ width: `${v.Progress}%` }} />
          <em style={{ left: `${v.Planned}%` }} title={t('planned', { n: v.Planned })} />
        </span>
        <span className={nGap < 0 ? 'text-danger' : 'text-muted'}>
          {t('planned', { n: v.Planned })}. {t(nGap < 0 ? 'behind' : nGap > 0 ? 'ahead' : 'onPlan', { n: Math.abs(nGap) })}
        </span>
      </div>
      <div className="card plan-card">
        <span className="text-muted">{t('currentPhase')}</span>
        <b className="is-text">{v.Current.slice(0, 2).join(', ') || (v.Progress >= 100 ? t('allDone') : '–')}</b>
        {v.Current.length > 2 && <span className="text-muted">{t('moreCount', { n: v.Current.length - 2 })}</span>}
      </div>
      <div className="card plan-card">
        <span className="text-muted">{t(nLeft < 0 ? 'overdue' : 'daysLeft')}</span>
        <b className={nLeft < 0 && v.Progress < 100 ? 'text-danger' : ''}>{Math.abs(nLeft)}</b>
        <span className="text-muted">{t('workdaysTo', { date: shortDate(Settings.End, sLang, true) })}</span>
      </div>
      <div className="card plan-card">
        <span className="text-muted">{t('activities')}</span>
        <b>
          {v.Done} / {v.Total}
        </b>
        <span className={v.Late ? 'text-danger' : 'text-muted'}>{t(v.Late ? 'lateCount' : 'noLate', { n: v.Late })}</span>
      </div>
      <div className="card plan-card">
        <span className="text-muted">{t('nextMilestone')}</span>
        <b className="is-text">{v.Milestone?.Name ?? '–'}</b>
        {v.Milestone && <span className={v.Milestone.Late ? 'text-danger' : 'text-muted'}>{shortDate(v.Milestone.Date, sLang, true)}</span>}
      </div>
    </section>
  )
}
