// Fase yang berjalan hari ini dan persennya, dari Timeline (backend/services/plan/plan_today.py)
import { usePrefs } from '../../shared/PrefsContext.jsx'

export const phaseText = (t, v) => (v ? t(`ph${v.State}`, { name: v.Name, date: v.Start }) : t('phNONE'))

export default function PhaseToday({ v }) {
  const { t } = usePrefs()
  const aHint = v ? [...v.Others.map((x) => `${x.Name} ${x.Progress}%`), ...v.Late.map((x) => t('phLateOne', { name: x.Name, n: x.Progress, date: x.End }))] : []
  const nLate = v?.State === 'RUN' ? v.Late.length : 0
  return (
    <span className="grid gap-1.5" title={aHint.join('\n') || undefined}>
      <span className="flex items-baseline justify-between gap-2">
        <span className={`min-w-0 truncate ${v ? 'font-semibold' : 'text-muted'}`}>{phaseText(t, v)}</span>
        {v && v.State !== 'NEXT' && <b>{v.Progress}%</b>}
      </span>
      <span className="project-bar">
        <i style={{ width: `${v?.Progress ?? 0}%` }} />
      </span>
      {(v?.Others.length > 0 || nLate > 0 || v?.State === 'LATE') && (
        <span className="flex flex-wrap gap-1.5">
          {v.Others.length > 0 && <span className="chip chip-gray">{t('phOthers', { n: v.Others.length })}</span>}
          {(nLate > 0 || v.State === 'LATE') && <span className="chip chip-red">{t('phLate', { n: nLate || v.Late.length })}</span>}
        </span>
      )}
    </span>
  )
}
