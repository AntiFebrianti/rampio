// =========================
// FORM SEMUA LOG: tambah, lihat, ubah, hapus. Hanya field yang diubah yang dikirim.
// Bila orang lain mengubah field yang sama, isian Anda tetap ada dan harus disimpan sekali lagi dengan sadar.
// =========================
import { Fragment, useState } from 'react'
import EditHistory from '../../shared/EditHistory.jsx'
import { formatDate } from '../../shared/format.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import { useAuth } from '../../shared/AuthContext.jsx'
import useAction from '../../shared/useAction.js'
import Evidence from '../files/Evidence.jsx'
import FieldInput from './FieldInput.jsx'
import { guestCan, guestField } from '../guest/rules.js'
import { dateLimits } from './dateRules.js'
import { isNeeded, missingFields } from './kinds.js'
import Rounds from './Rounds.jsx'
import StepsEditor from './StepsEditor.jsx'
import SimLink from './SimLink.jsx'
import Value from './Value.jsx'

const aWIDE = ['Title', 'Steps']
const aROUND_HEADS = ['headRetest', 'headRetestIssue']

export default function RecordForm({ vRow, vProject, vKind, bEdit, bDelete, sBusyWith, getOptions, vPreset, onCount, onSave, onDelete, onClose }) {
  const { t } = usePrefs()
  const { vUser } = useAuth()
  const bGuest = Boolean(vUser.Guest)
  const canWrite = (f) => bEdit && (!bGuest || guestCan(vKind, f, vRow, vUser))
  const aInputs = vKind.aFields.filter((f) => f.sType)
  const { bBusy, sError, setError, run } = useAction()
  const [vBase, setBase] = useState(() => vRow ?? { ...Object.fromEntries(aInputs.map((f) => [f.sKey, ''])), ...vKind.vNew, ...(bGuest && { RaisedBy: vUser.DisplayName }), Rounds: [] })
  const [vForm, setForm] = useState({ ...vBase, ...vPreset }) // vPreset: perubahan dari tabel yang perlu dilengkapi di sini
  const [aBad, setBad] = useState([])
  const [aPending, setPending] = useState([]) // gambar untuk data baru, dikirim setelah datanya tersimpan
  const [bAsk, setAsk] = useState(false)
  const vChanges = Object.fromEntries(aInputs.filter((f) => vForm[f.sKey] !== vBase[f.sKey]).map((f) => [f.sKey, vForm[f.sKey]]))
  const bChanged = Object.keys(vChanges).length > 0 || aPending.length > 0
  const bFix = vKind.bRisk ? false : vKind.bTest ? vForm.Status === 'FAILED' : !['OPEN', 'CLOSED'].includes(vForm.Status)
  const bFixed = bFix && ['DONE', 'PASSED', 'REOPENED'].includes(vKind.bTest ? vForm.RetestStatus : vForm.Status)
  // Client tidak perlu melihat field tim yang masih kosong
  const aShown = aInputs.filter((f) => (!f.show || f.show(vForm)) && (!bGuest || canWrite(f) || (vRow && vForm[f.sKey])))

  function setField(sKey, sValue) {
    setForm((v) => {
      const vNew = { ...v, [sKey]: sValue }
      if (sKey === 'Status' && vKind.bTest) vNew.RetestStatus = sValue === 'FAILED' ? v.RetestStatus || 'IN PROGRESS' : ''
      return vNew
    })
    setBad((a) => a.filter((s) => s !== sKey))
  }

  function submit() {
    if (!bEdit || (vRow && !bChanged)) return onClose() // tidak ada yang berubah; gambar sudah tersimpan sendiri
    const aMissing = missingFields(bGuest ? aInputs.filter(canWrite) : aInputs, vForm)
    setBad(aMissing.map((f) => f.sKey))
    if (aMissing.length) return setError(t('required', { names: aMissing.map((f) => f.sLabel).join(', ') }))
    run(
      async () => {
        const vValues = vRow ? vChanges : Object.fromEntries(aInputs.map((f) => [f.sKey, vForm[f.sKey]]))
        await onSave(vBase, vValues, aPending)
        onClose()
      },
      (vErr) => {
        setBad(vErr.aData?.Fields ?? [])
        const vLatest = vErr.sCode === 'REC_CONFLICT' && vErr.aData.Row
        if (!vLatest) return
        const sTheirs = vErr.aData.Fields.map((s) => `${aInputs.find((f) => f.sKey === s).sLabel}: "${vLatest[s]}"`).join('; ')
        setError(t('conflict', { values: sTheirs }))
        setBase(vLatest)
        setForm({ ...vLatest, ...vChanges })
      },
    )
  }

  function close() {
    if (!bChanged || bBusy) return onClose()
    setAsk('CLOSE')
  }

  if (bAsk)
    return (
      <Modal
        sTitle={bAsk === 'CLOSE' ? t('discardTitle') : t('deleteTitle', { id: vRow.Id })}
        onClose={() => setAsk(false)}
        vFoot={
          <>
            <Button sKind="plain" onClick={() => setAsk(false)}>
              {t('back')}
            </Button>
            <Button sKind="danger" bBusy={bBusy} onClick={bAsk === 'CLOSE' ? onClose : () => run(async () => { await onDelete(vRow); onClose() })}>
              {bAsk === 'CLOSE' ? t('discard') : t('delete')}
            </Button>
          </>
        }
      >
        <p>{bAsk === 'CLOSE' ? t('discardHint') : t('deleteHint')}</p>
        <Notice>{sError}</Notice>
      </Modal>
    )

  return (
    <Modal
      bWide
      sTitle={vRow ? vRow.Id : t(`${vKind.sPrefix}New`)}
      onClose={close}
      onSubmit={submit}
      vFoot={
        <>
          {vRow && bDelete && (
            <Button sKind="danger" className="mr-auto" onClick={() => setAsk('DELETE')}>
              {t('delete')}
            </Button>
          )}
          {(!vRow || bChanged) && (
            <Button sKind="plain" onClick={close}>
              {t('cancel')}
            </Button>
          )}
          {vRow && !bChanged ? (
            <Button onClick={onClose}>{t('done')}</Button>
          ) : (
            <Button type="submit" bBusy={bBusy}>
              {vRow ? t('save') : t('saveTo', { name: vProject.Name })}
            </Button>
          )}
        </>
      }
    >
      {sBusyWith && <Notice sType="info">{t('othersEditing', { name: sBusyWith })}</Notice>}
      <div className="form-grid">
        {aShown.map((f) => (
          <Fragment key={f.sKey}>
            {f.sHead && <h3 className="form-head">{t(f.sHead)}</h3>}
            {aROUND_HEADS.includes(f.sHead) && <Rounds aRounds={vBase.Rounds} />}
            {f.sType === 'steps' ? (
              <div className="is-wide">
                <StepsEditor sValue={vForm.Steps} onChange={(s) => setField('Steps', s)} disabled={!canWrite(f)} />
              </div>
            ) : (
              <div className={`field ${aWIDE.includes(f.sKey) || f.bWide ? 'is-wide' : ''} ${f.sType === 'text' || f.sType === 'issue' || f.sType === 'source' ? 'is-half' : ''} ${aBad.includes(f.sKey) ? 'is-bad' : ''}`}>
                <label htmlFor={`f-${f.sKey}`}>
                  {f.sLabel} {isNeeded(f, vForm) && <span className="text-danger">*</span>}
                </label>
                <FieldInput vField={bGuest ? guestField(vKind, f, vForm) : f} sValue={vForm[f.sKey] ?? ''} onChange={(s) => setField(f.sKey, s)} aOptions={f.sType === 'combo' || f.sType === 'multi' ? getOptions(f, vForm) : []} bBad={aBad.includes(f.sKey)} disabled={!canWrite(f)} iProject={vProject.ProjectId} sLog={vKind.sLog} sSelf={vRow?.Id} vLimits={f.sType === 'date' ? dateLimits(aInputs, f.sKey, vForm) : undefined} />
                {f.sKey === 'Expected' && <SimLink sUrl={vForm.Simulation} />}
                {(f.bLink || f.sType === 'url') && vBase[f.sKey] && !bChanged && (
                  <span className="field-hint">
                    {t('openIt')} <Value vField={f} sValue={vBase[f.sKey]} />
                  </span>
                )}
              </div>
            )}
          </Fragment>
        ))}
      </div>
      <Evidence sPath={`/projects/${vProject.ProjectId}/records/${vKind.sLog}`} {...{ vRow, bFix, bFixed, bEdit, aPending, setPending, onCount }} bManage={vProject.Access === 'MANAGE'} />
      <Notice>{sError}</Notice>
      {vRow && (
        <p className="text-muted">
          Created By {vRow.CreatedBy}, {formatDate(vRow.CreatedAt)}.
          {vRow.EndDate && ` End Date ${vRow.EndDate}.`}
        </p>
      )}
      {vRow && !bGuest && <RowHistory iProject={vProject.ProjectId} sId={vRow.Id} />}
    </Modal>
  )
}

function RowHistory({ iProject, sId }) {
  const { t } = usePrefs()
  const [bOpen, setOpen] = useState(false)
  return (
    <details className="row-history" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>{t('history')}</summary>
      {bOpen && <EditHistory iProject={iProject} sItem={sId} />}
    </details>
  )
}
