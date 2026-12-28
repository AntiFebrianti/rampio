// FASE baru atau yang sudah ada (Manage). Fase baru bisa diletakkan setelah fase lain atau barengan dengannya.
// Perubahan tanggalnya bisa ikut menggeser fase setelahnya. Tanpa itu, fasenya berjalan barengan.
import { useState } from 'react'
import { apiDelete, apiPost, apiPut } from '../../shared/api.service.js'
import Combo from '../../shared/Combo.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import DateSpan from './DateSpan.jsx'
import PhaseLogs from './PhaseLogs.jsx'
import { logPercent } from './ReopenDialog.jsx'
import { freeCode } from './phaseCode.js'
import { isDate, toDay, toIso } from './workdays.js'

export default function PhaseDialog({ sPath, vPlan, vCal, vPhase, aLogs, onSaved, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const vLast = vPlan.Phases.reduce((a, v) => (!a || v.End > a.End ? v : a), null)
  const nFirst = vCal.snap(vLast ? toDay(vLast.End) + 1 : toDay(vPlan.Settings.Start))
  const [sPlace, setPlace] = useState(vLast ? `AFTER:${vLast.PhaseId}` : '') // fase baru: setelah atau barengan dengan fase mana
  const [sName, setName] = useState(vPhase?.Name ?? '')
  const [aSpan, setSpan] = useState(vPhase ? [vPhase.Start, vPhase.End] : [toIso(nFirst), toIso(vCal.finish(nFirst, 5))])
  const [sGroup, setGroup] = useState(vPhase?.Group ?? '')
  const [sWeight, setWeight] = useState(String(vPhase?.Weight ?? 1))
  const [bMove, setMove] = useState(Boolean(vPhase)) // fase baru: yang lain tidak diubah, kecuali diminta
  const aBefore = vPhase?.Logs.map((v) => v.Code) ?? []
  const [aPicked, setPicked] = useState(aBefore)
  const [vNew, setNew] = useState({ sType: '', sName: null })
  const [bAsk, setAsk] = useState(false) // menunggu klik kedua untuk menghapus
  const bEndMoved = vPhase && aSpan[1] !== vPhase.End
  const aNext = vPlan.Phases.filter((v) => v.Status !== 'DONE' && (vPhase ? bEndMoved && v.PhaseId !== vPhase.PhaseId && v.Start > vPhase.End : v.Start >= aSpan[0]))
  const sNewName = (vNew.sName ?? sName).trim()
  const sNewCode = vNew.sType ? freeCode(sNewName, aLogs) : ''
  // Sudah dikonfirmasi walaupun ada yang belum PASSED, lalu tanggalnya dimundurkan: persennya kembali mengikuti log
  const vLogs = vPhase && logPercent(vPhase)
  const bDrop = Boolean(vPhase?.Closed && vLogs.nOpen && aSpan[1] >= vPlan.Today)
  const bWeight = vPlan.Settings.Method === 'MANUAL'
  const bOk = sName.trim() && isDate(aSpan[0]) && isDate(aSpan[1]) && aSpan[1] >= aSpan[0] && /^\d{1,3}$/.test(sWeight) && (!vNew.sType || sNewCode)

  function place(s) {
    setPlace(s)
    const [sHow, sId] = s.split(':')
    const vAt = vPlan.Phases.find((v) => String(v.PhaseId) === sId)
    const nStart = vCal.snap(sHow === 'AFTER' ? toDay(vAt.End) + 1 : toDay(vAt.Start))
    setSpan([toIso(nStart), toIso(vCal.finish(nStart, Math.max(1, vCal.count(toDay(aSpan[0]), toDay(aSpan[1])))))])
    if (sHow === 'WITH') setMove(false)
  }

  const send = (fnWork, sText) =>
    run(async () => {
      onSaved(await fnWork())
      toast(sText)
      onClose()
    })
  function submit() {
    const vBody = { name: sName, start: aSpan[0], end: aSpan[1], weight: Number(sWeight), group: sGroup, moveNext: aNext.length > 0 && bMove, ver: vPhase?.Ver ?? 0, logs: aPicked, ...(vNew.sType && { newLog: { type: vNew.sType, name: sNewName, code: sNewCode } }) }
    send(() => (vPhase ? apiPut(`${sPath}/phases/${vPhase.PhaseId}`, vBody) : apiPost(`${sPath}/phases`, vBody)), t('savedWhat', { what: sName.trim() }))
  }

  return (
    <Modal
      sTitle={vPhase ? vPhase.Name : t('phaseNew')}
      onClose={onClose}
      onSubmit={submit}
      aNeed={[[!sName.trim(), t('phaseName')], [!aSpan[0], t('startDate')], [!aSpan[1], t('endDate')], [!/^\d{1,3}$/.test(sWeight), t('weight')], [vNew.sType && !sNewCode, t('logName')]]}
      vFoot={
        <>
          {vPhase && (
            <Button sKind="danger" className="mr-auto" disabled={bBusy} onClick={() => (bAsk ? send(() => apiDelete(`${sPath}/phases/${vPhase.PhaseId}`), t('deleted', { id: vPhase.Name })) : setAsk(true))}>
              {t(bAsk ? 'deleteSure' : 'delete')}
            </Button>
          )}
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!bOk}>
            {t('save')}
          </Button>
        </>
      }
    >
      <Field sLabel={t('phaseName')} maxLength={100} value={sName} onChange={(e) => setName(e.target.value)} />
      <div className="field">
        <label htmlFor="phase-group">{t('phaseGroup')}</label>
        <Combo id="phase-group" sValue={sGroup} onChange={setGroup} aOptions={vPlan.Groups.map((g) => g.Name)} maxLength={60} />
        <p className="field-hint">{t('phaseGroupHint')}</p>
      </div>
      {!vPhase && vPlan.Phases.length > 0 && (
        <Select sLabel={t('placeAt')} value={sPlace} onChange={(e) => place(e.target.value)}>
          {['AFTER', 'WITH'].map((sHow) => (
            <optgroup key={sHow} label={t(`place${sHow}`)}>
              {vPlan.Phases.map((v) => (
                <option key={v.PhaseId} value={`${sHow}:${v.PhaseId}`}>
                  {t(`place${sHow}One`, { phase: v.Name })}
                </option>
              ))}
            </optgroup>
          ))}
        </Select>
      )}
      <DateSpan vCal={vCal} sStart={aSpan[0]} sEnd={aSpan[1]} onChange={(a, b) => setSpan([a, b])} />
      {bDrop && <Notice sType="warn">{t('dropWarn', { a: vPhase.Progress, b: vLogs.nPercent, n: vLogs.nOpen })}</Notice>}
      {vPhase && aSpan[0] !== vPhase.Start && vPhase.Activities.length > 0 && <p className="text-muted">{t('actsMove')}</p>}
      {aNext.length > 0 && (
        <label className="check">
          <input type="checkbox" checked={bMove} onChange={(e) => setMove(e.target.checked)} />
          <span>
            {t('moveNext', { n: aNext.length })}
            <span className="block text-[13px] text-muted">
              {aNext.map((v) => v.Name).join(', ')}. {!bMove && t('moveNot')}
            </span>
          </span>
        </label>
      )}
      <PhaseLogs {...{ vPlan, aLogs, aPicked, setPicked, vNew, setNew }} iPhase={vPhase?.PhaseId} sPhase={sName} />
      {bWeight && <Field sLabel={t('weight')} sHint={t('weightHint')} inputMode="numeric" maxLength={3} value={sWeight} onChange={(e) => setWeight(e.target.value)} />}
      {bAsk && (vPhase.Activities.length > 0 || vPhase.Logs.length > 0) && (
        <Notice>
          {vPhase.Activities.length > 0 && t('phaseDeleteHint', { n: vPhase.Activities.length })} {vPhase.Logs.length > 0 && t('phaseDeleteLogs')}
        </Notice>
      )}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
