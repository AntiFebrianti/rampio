// FASE baru atau yang sudah ada (Manage). Mundur atau maju bisa ikut menggeser fase setelahnya.
import { useState } from 'react'
import { apiDelete, apiPost, apiPut } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import DateSpan from './DateSpan.jsx'
import { isDate, toDay, toIso } from './workdays.js'

export default function PhaseDialog({ sPath, vPlan, vCal, vPhase, onSaved, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const sLast = vPlan.Phases.reduce((s, v) => (v.End > s ? v.End : s), '')
  const nFirst = vCal.snap(sLast ? toDay(sLast) + 1 : toDay(vPlan.Settings.Start))
  const [sName, setName] = useState(vPhase?.Name ?? '')
  const [aSpan, setSpan] = useState(vPhase ? [vPhase.Start, vPhase.End] : [toIso(nFirst), toIso(vCal.finish(nFirst, 5))])
  const [sWeight, setWeight] = useState(String(vPhase?.Weight ?? 1))
  const [bMove, setMove] = useState(true)
  const [bAsk, setAsk] = useState(false) // menunggu klik kedua untuk menghapus
  const aNext = vPhase && aSpan[1] !== vPhase.End ? vPlan.Phases.filter((v) => v.PhaseId !== vPhase.PhaseId && v.Start > vPhase.End && v.Status !== 'DONE') : []
  const bWeight = vPlan.Settings.Method === 'MANUAL'
  const bOk = sName.trim() && isDate(aSpan[0]) && isDate(aSpan[1]) && aSpan[1] >= aSpan[0] && /^\d{1,3}$/.test(sWeight)

  const send = (fnWork, sText) =>
    run(async () => {
      onSaved(await fnWork())
      toast(sText)
      onClose()
    })
  function submit() {
    const vBody = { name: sName, start: aSpan[0], end: aSpan[1], weight: Number(sWeight), moveNext: aNext.length > 0 && bMove, ver: vPhase?.Ver ?? 0 }
    send(() => (vPhase ? apiPut(`${sPath}/phases/${vPhase.PhaseId}`, vBody) : apiPost(`${sPath}/phases`, vBody)), t('savedWhat', { what: sName.trim() }))
  }

  return (
    <Modal
      sTitle={vPhase ? vPhase.Name : t('phaseNew')}
      onClose={onClose}
      onSubmit={submit}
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
      <DateSpan vCal={vCal} sStart={aSpan[0]} sEnd={aSpan[1]} onChange={(a, b) => setSpan([a, b])} />
      {vPhase && aSpan[0] !== vPhase.Start && vPhase.Activities.length > 0 && <p className="text-muted">{t('actsMove')}</p>}
      {aNext.length > 0 && (
        <label className="check">
          <input type="checkbox" checked={bMove} onChange={(e) => setMove(e.target.checked)} />
          <span>
            {t('moveNext', { n: aNext.length })}
            <span className="block text-muted">{aNext.map((v) => v.Name).join(', ')}</span>
          </span>
        </label>
      )}
      {bWeight && <Field sLabel={t('weight')} sHint={t('weightHint')} inputMode="numeric" maxLength={3} value={sWeight} onChange={(e) => setWeight(e.target.value)} />}
      {bAsk && vPhase.Activities.length > 0 && <Notice>{t('phaseDeleteHint', { n: vPhase.Activities.length })}</Notice>}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
