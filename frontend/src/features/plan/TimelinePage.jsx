// =========================
// TIMELINE: rencana project per fase dan aktivitas. Fase dan pengaturan: Manage. Aktivitas dan kemajuan: Edit.
// =========================
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { apiFetch, apiPut } from '../../shared/api.service.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { readLocal, writeLocal } from '../../shared/storage.js'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import useMobile from '../../shared/useMobile.js'
import { listValues } from '../master/tree.js'
import ActivityDialog from './ActivityDialog.jsx'
import Gantt from './Gantt.jsx'
import PhaseDialog from './PhaseDialog.jsx'
import PlanCards from './PlanCards.jsx'
import PlanDialog from './PlanDialog.jsx'
import { makeCalendar, rangeOf, shortDate, vZOOM } from './workdays.js'

const sZOOM = 'DFM_PLAN_ZOOM'
const nROOM = 1000 // lebar kira-kira yang tersedia untuk batang waktunya

export default function TimelinePage() {
  const { t, sLang } = usePrefs()
  const { vProject, vMaster, loadMaster } = useOutletContext()
  const toast = useToast()
  const bMobile = useMobile()
  const { sError, runLoad } = useAction()
  const [vPlan, setPlan] = useState(null)
  const [sPick, setPick] = useState(readLocal(sZOOM))
  const [bChart, setChart] = useState(false) // di HP: daftar dulu
  const [vDialog, setDialog] = useState(null) // { sType: PLAN | PHASE | ACT, vPhase, vAct }
  const sPath = `/projects/${vProject.ProjectId}/plan`
  const bManage = vProject.Access === 'MANAGE'
  const bEdit = vProject.Access !== 'VIEW'

  const load = useCallback(() => runLoad(async () => setPlan(await apiFetch(sPath))), [runLoad, sPath])
  // Perubahan orang lain terlihat saat kembali ke tab ini
  useEffect(() => {
    load()
    const back = () => document.visibilityState === 'visible' && load()
    document.addEventListener('visibilitychange', back)
    return () => document.removeEventListener('visibilitychange', back)
  }, [load])

  const vSettings = vPlan?.Settings
  const vCal = useMemo(() => vSettings && makeCalendar(vSettings), [vSettings])
  const close = () => setDialog(null)

  function saved(pPlan, pPic = '') {
    setPlan(pPlan)
    const aHave = listValues(vMaster, 'PIC')
    if (pPic.split(',').some((s) => s.trim() && !aHave.includes(s.trim()))) loadMaster().catch(() => {})
  }

  async function setProgress(vPhase, vAct, nValue) {
    try {
      setPlan(await apiPut(`${sPath}/progress`, { phaseId: vPhase.PhaseId, actId: vAct?.ActId ?? 0, progress: nValue }))
      toast(`${(vAct ?? vPhase).Name}: ${nValue}%`)
    } catch (vErr) {
      toast(`${(vAct ?? vPhase).Name}: ${vErr.message}`, 'error')
      load()
    }
  }

  function zoom(s) {
    setPick(s)
    writeLocal(sZOOM, s)
  }

  let sZoom = sPick
  if (vSettings && !vZOOM[sPick]) {
    const [a, b] = rangeOf(vPlan)
    sZoom = Object.keys(vZOOM).find((s) => (b - a) * vZOOM[s] <= nROOM) ?? 'MONTH'
  }

  return (
    <main className="page is-full">
      <div className="page-head">
        <div className="min-w-0">
          <h1 className="page-title">Timeline</h1>
          {vSettings && (
            <p className="text-muted">
              {vSettings.Client && `${vSettings.Client}, `}
              {shortDate(vSettings.Start, sLang, true)} – {shortDate(vSettings.End, sLang, true)}
            </p>
          )}
        </div>
        {vSettings && (
          <div className="page-actions">
            {bMobile && (
              <div className="segmented" role="group" aria-label={t('viewAs')}>
                {[false, true].map((b) => (
                  <button key={String(b)} type="button" aria-pressed={bChart === b} onClick={() => setChart(b)}>
                    {b ? 'Gantt' : t('list')}
                  </button>
                ))}
              </div>
            )}
            {(!bMobile || bChart) && (
              <div className="segmented" role="group" aria-label={t('scale')}>
                {Object.keys(vZOOM).map((s) => (
                  <button key={s} type="button" aria-pressed={sZoom === s} onClick={() => zoom(s)}>
                    {t(`zoom${s}`)}
                  </button>
                ))}
              </div>
            )}
            {bManage && (
              <>
                <Button sKind="plain" onClick={() => setDialog({ sType: 'PLAN' })}>
                  <Icon sName="gear" />
                  {t('planSettings')}
                </Button>
                <Button onClick={() => setDialog({ sType: 'PHASE' })}>
                  <Icon sName="plus" />
                  {t('phase')}
                </Button>
              </>
            )}
          </div>
        )}
      </div>
      <Notice>{sError}</Notice>
      {!vPlan && !sError && <p className="text-muted">{t('loading')}</p>}
      {vPlan && !vSettings && (
        <div className="card empty">
          <b>{t('planNone')}</b>
          <span className="text-muted">{t(bManage ? 'planNoneHint' : 'planNoneView')}</span>
          {bManage && <Button onClick={() => setDialog({ sType: 'PLAN' })}>{t('planCreate')}</Button>}
        </div>
      )}
      {vSettings && (
        <>
          <PlanCards vPlan={vPlan} />
          {vPlan.Summary.OverEnd && <Notice sType="warn">{t('overEnd', { last: shortDate(vPlan.Summary.LastDate, sLang, true), end: shortDate(vSettings.End, sLang, true) })}</Notice>}
          {vSettings.Method === 'MANUAL' && vPlan.Phases.length > 0 && vPlan.Phases.every((v) => !v.Weight) && <Notice sType="warn">{t('noWeight')}</Notice>}
          {vPlan.Phases.length ? (
            <Gantt vPlan={vPlan} vCal={vCal} sZoom={sZoom} bLanes={!bMobile || bChart} bEdit={bEdit} bManage={bManage} onPhase={(vPhase) => setDialog({ sType: 'PHASE', vPhase })} onAdd={(vPhase) => setDialog({ sType: 'ACT', vPhase })} onActivity={(vPhase, vAct) => setDialog({ sType: 'ACT', vPhase, vAct })} onProgress={setProgress} />
          ) : (
            <div className="card empty">
              <b>{t('noPhase')}</b>
            </div>
          )}
        </>
      )}
      {vDialog?.sType === 'PLAN' && <PlanDialog sPath={sPath} vSettings={vSettings} sToday={vPlan.Today} onSaved={saved} onClose={close} />}
      {vDialog?.sType === 'PHASE' && <PhaseDialog sPath={sPath} vPlan={vPlan} vCal={vCal} vPhase={vDialog.vPhase} onSaved={saved} onClose={close} />}
      {vDialog?.sType === 'ACT' && <ActivityDialog sPath={sPath} vCal={vCal} vPhase={vDialog.vPhase} vAct={vDialog.vAct} bEdit={bEdit} aPics={listValues(vMaster, 'PIC')} onSaved={saved} onClose={close} />}
    </main>
  )
}
