// =========================
// REPORT untuk client: dilihat di layar (share screen) atau diunduh sebagai PDF dan PPT. Hanya untuk tim, tidak ada di link client.
// =========================
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { apiFetch } from '../../shared/api.service.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import Present from './Present.jsx'
import Slide from './Slide.jsx'
import { timelineSlides } from './timelineSlides.js'

// TPI-CTH-Timeline-20261224. Bagian yang kosong dilewati.
const fileName = (vPlan, vProject) => [vPlan.Team, vPlan.Settings.ClientLabel || vProject.Code, 'Timeline', vPlan.Today.replaceAll('-', '')].filter(Boolean).join('-').replace(/[^\w .-]/g, '')

function download(vBlob, sName) {
  const sUrl = URL.createObjectURL(vBlob)
  const vLink = Object.assign(document.createElement('a'), { href: sUrl, download: sName })
  vLink.click()
  setTimeout(() => URL.revokeObjectURL(sUrl), 60_000)
}

export default function ReportPage() {
  const { t, sLang } = usePrefs()
  const { vProject } = useOutletContext()
  const toast = useToast()
  const { bBusy, sError: sFail, run } = useAction()
  const { sError, runLoad } = useAction()
  const [vPlan, setPlan] = useState(null)
  const [bPercent, setPercent] = useState(true)
  const [bDays, setDays] = useState(true)
  const [bShow, setShow] = useState(false)

  const sPath = `/projects/${vProject.ProjectId}/plan`
  const load = useCallback(() => runLoad(async () => setPlan(await apiFetch(sPath))), [runLoad, sPath])
  useEffect(() => {
    load()
  }, [load])

  const aSlides = useMemo(() => (vPlan?.Phases.length ? timelineSlides({ vPlan, vProject, sLang, t, bPercent, bDays }) : []), [vPlan, vProject, sLang, t, bPercent, bDays])

  // Pustakanya besar, jadi baru dimuat saat tombolnya ditekan
  const save = (sType) =>
    run(async () => {
      const sName = fileName(vPlan, vProject)
      const vBlob = sType === 'pdf' ? (await import('./toPdf.js')).toPdf(aSlides, sName) : await (await import('./toPptx.js')).toPptx(aSlides, sName)
      download(vBlob, `${sName}.${sType}`)
      toast(t('fileSaved', { name: `${sName}.${sType}` }))
    })

  return (
    <main className="page is-full">
      <div className="page-head">
        <div className="min-w-0">
          <h1 className="page-title">Report</h1>
          <p className="text-muted">{t('reportHint')}</p>
        </div>
        {aSlides.length > 0 && (
          <div className="page-actions">
            <Button sKind="plain" onClick={() => setShow(true)}>
              <Icon sName="report" />
              {t('present')}
            </Button>
            <Button sKind="plain" disabled={bBusy} onClick={() => save('pptx')}>
              <Icon sName="download" />
              PPT
            </Button>
            <Button disabled={bBusy} onClick={() => save('pdf')}>
              <Icon sName="download" />
              PDF
            </Button>
          </div>
        )}
      </div>
      <Notice>{sError || sFail}</Notice>
      {!vPlan && !sError && <p className="text-muted">{t('loading')}</p>}
      {vPlan && !aSlides.length && (
        <div className="card empty">
          <b>{t(vPlan.Settings ? 'noPhase' : 'planNone')}</b>
          <span className="text-muted">{t('reportEmpty')}</span>
          <Link className="btn btn-primary" to={`/p/${vProject.Code}/timeline`}>
            {t('openTimeline')}
          </Link>
        </div>
      )}
      {aSlides.length > 0 && (
        <>
          <div className="flex flex-wrap gap-x-4">
            {[
              [bPercent, setPercent, 'showPercent'],
              [bDays, setDays, 'showDays'],
            ].map(([b, set, s]) => (
              <label key={s} className="check">
                <input type="checkbox" checked={b} onChange={(e) => set(e.target.checked)} />
                {t(s)}
              </label>
            ))}
          </div>
          {!vPlan.Settings.Client && <Notice sType="warn">{t('noClient')}</Notice>}
          <div className="report-list">
            {aSlides.map((a, i) => (
              <Slide key={i} aShapes={a} sLabel={`Timeline ${i + 1} / ${aSlides.length}`} />
            ))}
          </div>
        </>
      )}
      {bShow && <Present aSlides={aSlides} onClose={() => setShow(false)} />}
    </main>
  )
}
