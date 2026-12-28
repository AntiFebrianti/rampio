// =========================
// WARNA PROJECT (Admin & Manage). Berlaku untuk semua orang di project ini, jadi warna selalu berarti project yang sama.
// =========================
import { useState } from 'react'
import { apiPut } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { colorStyle, inkRatio, isSeen, isSimilar } from './color.js'
import ColorPicker from './ColorPicker.jsx'

export default function ProjectColor({ vProject }) {
  const { t, sLang } = usePrefs()
  const { aProjects, put } = useProjects()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sColor, setColor] = useState(vProject.Color)
  const bSeen = isSeen(sColor)
  const vTwin = aProjects.find((v) => v.ProjectId !== vProject.ProjectId && isSimilar(v.Color, sColor))

  const save = () =>
    run(async () => {
      put(await apiPut(`/projects/${vProject.ProjectId}/color`, { color: sColor === vProject.DefaultColor ? '' : sColor }))
      toast(t('savedWhat', { what: t('projectColor') }))
    })

  return (
    <section className="card project-panel">
      <div>
        <h2 className="text-lg font-bold">{t('projectColor')}</h2>
        <p className="text-muted">{t('colorHint')}</p>
      </div>
      <div className="color-sample" style={colorStyle(sColor)}>
        <span className="project-code">{vProject.Code}</span>
        <b>{vProject.Name}</b>
      </div>
      <ColorPicker sColor={sColor} onChange={setColor} />
      {bSeen && (
        <p className="flex flex-wrap items-center gap-2">
          <span className="chip chip-green">{t('colorRatio', { n: inkRatio(sColor).toLocaleString(sLang === 'ID' ? 'id-ID' : 'en-GB', { maximumFractionDigits: 1 }) })}</span>
          <span className="text-[13px] text-muted">{t(colorStyle(sColor)['--p-ink'] === '#ffffff' ? 'colorWhite' : 'colorBlack')}</span>
        </p>
      )}
      {!bSeen && <Notice>{t('colorUnseen')}</Notice>}
      {bSeen && vTwin && <Notice sType="info">{t('colorTwin', { name: vTwin.Name })}</Notice>}
      <Notice>{sError}</Notice>
      <div className="flex flex-wrap gap-2.5">
        <Button bBusy={bBusy} disabled={!bSeen || sColor === vProject.Color} onClick={save}>
          {t('save')}
        </Button>
        {sColor !== vProject.DefaultColor && (
          <Button sKind="plain" disabled={bBusy} onClick={() => setColor(vProject.DefaultColor)}>
            {t('colorDefault')}
          </Button>
        )}
      </div>
    </section>
  )
}
