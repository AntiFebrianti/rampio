// =========================
// TIMELINE: rencana project per fase dan aktivitas. Fase dan pengaturan: Manage. Aktivitas dan kemajuan: Edit.
// =========================
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useOutletContext, useSearchParams } from 'react-router-dom'
import { apiFetch, apiPost, apiPut } from '../../shared/api.service.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { readLocal, writeLocal } from '../../shared/storage.js'
import { useSticky } from '../../shared/sticky.js'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import useMobile from '../../shared/useMobile.js'
import { listValues } from '../master/tree.js'
import ActivityDialog from './ActivityDialog.jsx'
import ConfirmDialog from './ConfirmDialog.jsx'
import Gantt from './Gantt.jsx'
import PasteDialog from './PasteDialog.jsx'
import PhaseDialog from './PhaseDialog.jsx'
import PlanCards from './PlanCards.jsx'
import PlanDialog from './PlanDialog.jsx'
import ReopenDialog, { logPercent } from './ReopenDialog.jsx'
import { makeCalendar, rangeOf, shortDate, vZOOM } from './workdays.js'

const sZOOM = 'DFM_PLAN_ZOOM'
const nROOM = 1000 // lebar kira-kira yang tersedia untuk batang waktunya

const vWORDS = { SIT: ['SIT'], UAT_INT: ['UAT'], UAT_EXT: ['UAT'], SUPPORT: ['HYPERCARE', 'SUPPORT', 'WARRANTY'], UT: ['UT', 'UNIT'] }
function fits(vLog, sPhase) {
  const aWords = sPhase.toUpperCase().split(/[^A-Z0-9]+/)
  return aWords.includes(vLog.Name.toUpperCase()) || (vWORDS[vLog.Type] ?? []).some((s) => aWords.includes(s))
}

export default function TimelinePage() {
  const { t, sLang } = usePrefs()
  const { vProject, vMaster, loadMaster, aLogs, loadLogs } = useOutletContext()
  const [vParams, setParams] = useSearchParams()
  const bNew = vParams.has('new') // baru saja dibuat dengan pilihan "Dengan Timeline"
  const toast = useToast()
  const bMobile = useMobile()
  const { sError, runLoad } = useAction()
  const [vPlan, setPlan] = useState(null)
  const [sPick, setPick] = useState(readLocal(sZOOM))
  const [bChart, setChart] = useSticky('chart', false) // di HP: daftar dulu
  const [vDialog, setDialog] = useState(bNew ? { sType: 'PLAN' } : null) // { sType: PLAN | PHASE | ACT | PASTE | DONE | REOPEN, vPhase, vAct }
  const [bLater, setLater] = useSticky('later', false) // usulan menghubungkan log ditutup dulu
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
  function close() {
    setDialog(null)
    if (bNew) setParams({}, { replace: true })
  }

  function saved(pPlan, pPic = '') {
    setPlan(pPlan)
    loadLogs().catch(() => {}) // log baru muncul di sidebar, dan kuncinya ikut diperbarui
    const aHave = listValues(vMaster, 'PIC')
    if (pPic.split(',').some((s) => s.trim() && !aHave.includes(s.trim()))) loadMaster().catch(() => {})
  }

  // Selama masa fase persennya mengikuti log, jadi belum bisa dikonfirmasi. Setelah lewat, yang belum PASSED ditanyakan dulu. Begitu juga membuka lagi.
  function changeProgress(vPhase, vAct, nValue) {
    const nLeft = logPercent(vPhase).nOpen
    if (!vAct && nValue >= 100 && nLeft && vPhase.End >= vPlan.Today) return toast(t('notPassedYet', { n: nLeft, date: shortDate(vPhase.End, sLang) }), 'warn')
    if (!vAct && nValue >= 100 && vPhase.Logs.some((v) => v.IsTest) && (nLeft || vPhase.Mode === 'OWN')) return setDialog({ sType: 'DONE', vPhase, nLeft })
    if (!vAct && nValue < 100 && (vPhase.Locked || (vPhase.Mode === 'LOG' && vPhase.Progress >= 100))) return setDialog({ sType: 'REOPEN', vPhase })
    return setProgress(vPhase, vAct, nValue)
  }

  async function setProgress(vPhase, vAct, nValue) {
    return change(vPhase, vAct, () => apiPut(`${sPath}/progress`, { phaseId: vPhase.PhaseId, actId: vAct?.ActId ?? 0, progress: nValue }))
  }

  async function change(vPhase, vAct, fnWork) {
    try {
      const vNew = await fnWork()
      const vNow = vNew.Phases.find((p) => p.PhaseId === vPhase.PhaseId)
      setPlan(vNew)
      loadLogs().catch(() => {})
      toast(`${(vAct ?? vPhase).Name}: ${(vAct ? vNow.Activities.find((v) => v.ActId === vAct.ActId) : vNow).Progress}%`)
    } catch (vErr) {
      toast(`${(vAct ?? vPhase).Name}: ${vErr.message}`, 'error')
      load()
    }
  }

  const reopen = (vPhase) => change(vPhase, null, () => apiPost(`${sPath}/phases/${vPhase.PhaseId}/reopen`))

  // Rencana yang dibuat sebelum log bisa dihubungkan: diusulkan dari nama fasenya
  const aMatch = (vPlan?.LooseLogs ?? []).flatMap((l) => {
    const p = vPlan.Phases.find((x) => !x.Logs.length && fits(l, x.Name))
    return p ? [[l, p]] : []
  })
  async function linkAll() {
    try {
      saved(await apiPut(`${sPath}/logs`, { links: Object.fromEntries(aMatch.map(([l, p]) => [l.Code, p.PhaseId])) }))
      toast(t('savedWhat', { what: 'Timeline' }))
    } catch (vErr) {
      toast(vErr.message, 'error')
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
                <Button sKind="plain" onClick={() => setDialog({ sType: 'PASTE' })}>
                  <Icon sName="copy" />
                  {t('pasteExcel')}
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
          {bManage && !bLater && aMatch.length > 0 && (
            <div className="notice notice-info flex flex-wrap items-center gap-x-4 gap-y-2">
              <span className="min-w-0 flex-1 basis-72">
                {t('linkIdea')} <b>{aMatch.map(([l, p]) => `${l.Name} → ${p.Name}`).join(', ')}</b>
              </span>
              <Button bSmall onClick={linkAll}>
                {t('linkNow')}
              </Button>
              <Button bSmall sKind="plain" onClick={() => setLater(true)}>
                {t('later')}
              </Button>
            </div>
          )}
          {vPlan.Phases.length ? (
            <Gantt sBase={`/p/${vProject.Code}`} vPlan={vPlan} vCal={vCal} sZoom={sZoom} bLanes={!bMobile || bChart} bEdit={bEdit} bManage={bManage} onPhase={(vPhase) => setDialog({ sType: 'PHASE', vPhase })} onAdd={(vPhase) => setDialog({ sType: 'ACT', vPhase })} onActivity={(vPhase, vAct) => setDialog({ sType: 'ACT', vPhase, vAct })} onProgress={changeProgress} />
          ) : (
            <div className="card empty">
              <b>{t('noPhase')}</b>
            </div>
          )}
        </>
      )}
      {vDialog?.sType === 'PLAN' && vPlan && aLogs && <PlanDialog aLogs={aLogs} bSkip={bNew} sPath={sPath} vSettings={vSettings} sToday={vPlan.Today} onPaste={() => setDialog({ sType: 'PASTE' })} onSaved={saved} onClose={close} />}
      {vDialog?.sType === 'PASTE' && vSettings && <PasteDialog sPath={sPath} vPlan={vPlan} onSaved={saved} onClose={close} />}
      {vDialog?.sType === 'PHASE' && <PhaseDialog sPath={sPath} vPlan={vPlan} vCal={vCal} vPhase={vDialog.vPhase} aLogs={aLogs ?? []} onSaved={saved} onClose={close} />}
      {vDialog?.sType === 'DONE' && (
        <ConfirmDialog sTitle={t('doneTitle', { phase: vDialog.vPhase.Name })} sButton={t('doneYes')} onYes={() => setProgress(vDialog.vPhase, null, 100)} onClose={close}>
          <p>{vDialog.nLeft ? t('doneLeft', { n: vDialog.nLeft }) : t('doneEmpty')}</p>
          <p className="text-muted">{t(vDialog.vPhase.End < vPlan.Today ? 'doneLock' : 'doneHint')}</p>
        </ConfirmDialog>
      )}
      {vDialog?.sType === 'REOPEN' && <ReopenDialog vPhase={vDialog.vPhase} onYes={() => reopen(vDialog.vPhase)} onClose={close} />}
      {vDialog?.sType === 'ACT' && <ActivityDialog sPath={sPath} vCal={vCal} vPhase={vDialog.vPhase} vAct={vDialog.vAct} bEdit={bEdit} bManage={bManage} aPics={listValues(vMaster, 'PIC')} onSaved={saved} onClose={close} />}
    </main>
  )
}
