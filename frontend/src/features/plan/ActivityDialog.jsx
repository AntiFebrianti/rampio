// AKTIVITAS atau milestone di dalam satu fase (Edit). User View membukanya hanya untuk membaca.
import { useState } from 'react'
import { apiDelete, apiPost, apiPut } from '../../shared/api.service.js'
import Combo from '../../shared/Combo.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import DateSpan from './DateSpan.jsx'
import ProgressSelect from './ProgressSelect.jsx'
import { isDate, toDay, toIso } from './workdays.js'

// Aktivitas baru dimulai setelah aktivitas terakhir, tetapi tetap di dalam fasenya
function firstDay(vCal, vPhase) {
  const sLast = vPhase.Activities.filter((v) => !v.Milestone).reduce((s, v) => (v.End > s ? v.End : s), '')
  const nDay = vCal.snap(sLast ? toDay(sLast) + 1 : toDay(vPhase.Start))
  return toIso(Math.min(nDay, toDay(vPhase.End)))
}

export default function ActivityDialog({ sPath, vCal, vPhase, vAct, bEdit, bManage, aPics, onSaved, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [v, setV] = useState(() => {
    const sDay = firstDay(vCal, vPhase)
    return vAct ?? { Name: '', Pic: '', Notes: '', Start: sDay, End: sDay, Milestone: false, Doc: false, Sign: false, Progress: 0, Ver: 0 }
  })
  const [bNone, setNone] = useState(Boolean(vAct && !vAct.Start)) // tanggalnya belum pasti
  const [bAsk, setAsk] = useState(false)
  const bShut = vPhase.Locked && !bManage // persennya tidak bisa diturunkan dan aktivitasnya tidak bisa dihapus
  const bFixed = Boolean(bShut && vAct?.Progress >= 100)
  const set = (vNew) => setV((x) => ({ ...x, ...vNew }))
  const sEnd = v.Milestone ? v.Start : v.End
  const bOk = v.Name.trim() && (bNone || (isDate(v.Start) && isDate(sEnd) && sEnd >= v.Start))
  const bOutside = bOk && !bNone && (v.Start < vPhase.Start || sEnd > vPhase.End)
  function undated(bOn) {
    setNone(bOn)
    if (bOn || v.Start) return
    const sDay = firstDay(vCal, vPhase)
    set({ Start: sDay, End: sDay })
  }
  const sActs = `${sPath}/phases/${vPhase.PhaseId}/activities`

  const send = (fnWork, sText) =>
    run(async () => {
      onSaved(await fnWork(), v.Pic)
      toast(sText)
      onClose()
    })
  function submit() {
    const vBody = { name: v.Name, pic: v.Pic, notes: v.Notes, start: bNone ? null : v.Start, end: bNone ? null : sEnd, milestone: v.Milestone, doc: v.Doc, sign: v.Sign, progress: v.Progress, ver: v.Ver }
    send(() => (vAct ? apiPut(`${sActs}/${vAct.ActId}`, vBody) : apiPost(sActs, vBody)), t('savedWhat', { what: v.Name.trim() }))
  }

  return (
    <Modal
      sTitle={vAct ? vAct.Name : t('actNew', { phase: vPhase.Name })}
      onClose={onClose}
      onSubmit={bEdit ? submit : undefined}
      aNeed={bEdit ? [[!v.Name.trim(), t(v.Milestone ? 'milestoneName' : 'actName')], [!bNone && !v.Start, t(v.Milestone ? 'date' : 'startDate')], [!bNone && !v.Milestone && !v.End, t('endDate')]] : []}
      vFoot={
        <>
          {vAct && bEdit && !bShut && (
            <Button sKind="danger" className="mr-auto" disabled={bBusy} onClick={() => (bAsk ? send(() => apiDelete(`${sActs}/${vAct.ActId}`), t('deleted', { id: vAct.Name })) : setAsk(true))}>
              {t(bAsk ? 'deleteSure' : 'delete')}
            </Button>
          )}
          <Button sKind="plain" onClick={onClose}>
            {t(bEdit ? 'cancel' : 'close')}
          </Button>
          {bEdit && (
            <Button type="submit" bBusy={bBusy} disabled={!bOk}>
              {t('save')}
            </Button>
          )}
        </>
      }
    >
      <fieldset disabled={!bEdit} className="contents">
        {bEdit && bShut && <Notice sType="info">{t('phaseShut')}</Notice>}
        <Field sLabel={t(v.Milestone ? 'milestoneName' : 'actName')} maxLength={100} value={v.Name} onChange={(e) => set({ Name: e.target.value })} />
        <label className="check">
          <input type="checkbox" disabled={bFixed} checked={v.Milestone} onChange={(e) => set({ Milestone: e.target.checked, Progress: v.Progress >= 100 ? 100 : e.target.checked ? 0 : v.Progress })} />
          <span>
            Milestone
            <span className="block text-muted">{t('milestoneHint')}</span>
          </span>
        </label>
        {!bNone && (v.Milestone ? <Field sLabel={t('date')} type="date" value={v.Start} onChange={(e) => set({ Start: e.target.value })} /> : <DateSpan vCal={vCal} sStart={v.Start} sEnd={v.End} onChange={(Start, End) => set({ Start, End })} />)}
        <label className="check">
          <input type="checkbox" checked={bNone} onChange={(e) => undated(e.target.checked)} />
          {t('undated')}
        </label>
        {vPhase.Logs.some((x) => x.IsTest) && <p className="text-muted">{t('actsOnlyPlan', { phase: vPhase.Name })}</p>}
        {bOutside && <Notice sType="warn">{t('outside', { phase: vPhase.Name, a: vPhase.Start, b: vPhase.End })}</Notice>}
        <div className="field">
          <label htmlFor="act-pic">PIC</label>
          <Combo id="act-pic" bMulti disabled={!bEdit} sValue={v.Pic} onChange={(Pic) => set({ Pic })} aOptions={aPics} />
        </div>
        {v.Milestone ? (
          <label className="check">
            <input type="checkbox" disabled={bFixed} checked={v.Progress >= 100} onChange={(e) => set({ Progress: e.target.checked ? 100 : 0 })} />
            {t('reached')}
          </label>
        ) : (
          <div className="field">
            <label htmlFor="act-done">Progress</label>
            <ProgressSelect id="act-done" disabled={bFixed} nValue={v.Progress} onChange={(Progress) => set({ Progress })} />
          </div>
        )}
        <div className="field">
          <span className="plan-label">{t('deliverable')}</span>
          <div className="flex flex-wrap gap-x-4">
            <label className="check">
              <input type="checkbox" checked={v.Doc} onChange={(e) => set({ Doc: e.target.checked })} />
              {t('isDoc')}
            </label>
            <label className="check">
              <input type="checkbox" checked={v.Sign} onChange={(e) => set({ Sign: e.target.checked })} />
              {t('isSign')}
            </label>
          </div>
        </div>
        <div className="field">
          <label htmlFor="act-notes">{t('notes')}</label>
          <textarea id="act-notes" rows={3} maxLength={2000} className="field-input" value={v.Notes} onChange={(e) => set({ Notes: e.target.value })} />
        </div>
      </fieldset>
      <Notice>{sError}</Notice>
    </Modal>
  )
}
