// REPORT TIMELINE: jadwal terbaru saja, tanpa periode. Tidak disimpan, karena selalu dibuat dari Timeline sekarang.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { apiFetch } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useSticky } from '../../shared/sticky.js'
import { Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { LateNotice, NoPlan } from './notices.jsx'
import Slide from './Slide.jsx'
import SlideActions from './SlideActions.jsx'
import { timelineSlides } from './timelineSlides.js'

// TPI-CTH-Timeline-20261224. Bagian yang kosong dilewati.
const fileName = (vPlan, vProject) => [vPlan.Team, vPlan.Settings.ClientLabel || vProject.Code, 'Timeline', vPlan.Today.replaceAll('-', '')].filter(Boolean).join('-').replace(/[^\w .-]/g, '')

export default function TimelineReport() {
  const { t } = usePrefs()
  const { vProject } = useOutletContext()
  const { sError, runLoad } = useAction()
  const [vPlan, setPlan] = useState(null)
  const [bPercent, setPercent] = useSticky('tlPercent', true)
  const [bDays, setDays] = useSticky('tlDays', true)
  const [bDetail, setDetail] = useSticky('tlDetail', false)
  const [bPic, setPic] = useSticky('tlPic', false)

  const sPath = `/projects/${vProject.ProjectId}/plan`
  const load = useCallback(() => runLoad(async () => setPlan(await apiFetch(sPath))), [runLoad, sPath])
  useEffect(() => {
    load()
  }, [load])

  const aSlides = useMemo(() => (vPlan?.Phases.length ? timelineSlides({ vPlan, vProject, bPercent, bDays, bDetail, bPic }) : []), [vPlan, vProject, bPercent, bDays, bDetail, bPic])

  if (!vPlan) return sError ? <Notice>{sError}</Notice> : <p className="text-muted">{t('loading')}</p>
  if (!aSlides.length) return <NoPlan vPlan={vPlan} />
  return (
    <>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="segmented" role="group" aria-label={t('reportSize')}>
          {[false, true].map((b) => (
            <button key={String(b)} type="button" aria-pressed={bDetail === b} onClick={() => setDetail(b)}>
              {b ? 'Detail' : 'Summary'}
            </button>
          ))}
        </div>
        {[
          [bPercent, setPercent, 'showPercent'],
          [bDays, setDays, 'showDays'],
          ...(bDetail ? [[bPic, setPic, 'showPic']] : []),
        ].map(([b, set, s]) => (
          <label key={s} className="check">
            <input type="checkbox" checked={b} onChange={(e) => set(e.target.checked)} />
            {t(s)}
          </label>
        ))}
        <div className="page-actions">
          <SlideActions aSlides={aSlides} sName={fileName(vPlan, vProject)} />
        </div>
      </div>
      <LateNotice vPlan={vPlan} />
      {!vPlan.Settings.Client && (
        <p className="notice notice-warn">
          {t('noClient')}{' '}
          <Link to={`/p/${vProject.Code}/timeline`} className="link">
            {t('openTimeline')}
          </Link>
        </p>
      )}
      <div className="report-list">
        {aSlides.map((a, i) => (
          <Slide key={i} aShapes={a} sLabel={`Timeline ${i + 1} / ${aSlides.length}`} />
        ))}
      </div>
    </>
  )
}
