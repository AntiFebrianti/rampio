// =========================
// ATUR LOG (Admin & Manage): nama log, nama field, field yang tampil, dan field tambahan
// Field wajib hanya bisa diganti namanya. Isi field yang disembunyikan tetap tersimpan.
// =========================
import { useRef, useState } from 'react'
import { useNavigate, useOutletContext } from 'react-router-dom'
import { apiDelete, apiPut } from '../../shared/api.service.js'
import Icon from '../../shared/Icon.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, IconButton, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import PhaseSelect from '../plan/PhaseSelect.jsx'
import { allFields } from '../records/kinds.js'

const aTYPES = [['LINE', 'typeLine'], ['TEXT', 'typeText'], ['DATE', 'typeDate'], ['NUMBER', 'typeNumber'], ['CHOICE', 'typeChoice']]

export default function LogSettings({ vLog, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const navigate = useNavigate()
  const { vProject, setLogs, loadLogs } = useOutletContext()
  const { bBusy, sError, run } = useAction()
  const nNext = useRef(0)
  const aBase = allFields(vLog).filter((f) => f.sType && !f.bCustom) // field otomatis tidak diatur
  const [sName, setName] = useState(vLog.Name)
  const [iPhase, setPhase] = useState(vLog.PhaseId)
  const [vLabels, setLabels] = useState(() => Object.fromEntries(aBase.map((f) => [f.sKey, f.sLabel])))
  const [aHidden, setHidden] = useState(vLog.Hidden)
  const [aCustom, setCustom] = useState(() => vLog.Custom.map((v) => ({ ...v, sId: v.Key, sOptions: v.Options.join('\n') })))
  const [bAsk, setAsk] = useState(false)
  const sPath = `/projects/${vProject.ProjectId}/logs/${vLog.Code}`
  const sFlow = vLog.IsTest ? 'RetestStatus' : 'Status'

  const setOne = (sId, pChange) => setCustom((a) => a.map((v) => (v.sId === sId ? { ...v, ...pChange } : v)))
  const toggle = (sKey) => setHidden((a) => (a.includes(sKey) ? a.filter((s) => s !== sKey) : [...a, sKey]))

  const save = () =>
    run(async () => {
      if (sName.trim() !== vLog.Name) setLogs(await apiPut(sPath, { name: sName }))
      setLogs(
        await apiPut(`${sPath}/fields`, {
          labels: Object.fromEntries(aBase.map((f) => [f.sKey, vLabels[f.sKey].trim() || f.sOriginal])),
          hidden: aHidden,
          custom: aCustom.map((v) => ({ Key: v.Key, Label: v.Label, Type: v.Type, Options: v.sOptions.split('\n').filter((s) => s.trim()), Hidden: v.Hidden })),
        }),
      )
      if (iPhase !== vLog.PhaseId) {
        await apiPut(`/projects/${vProject.ProjectId}/plan/logs`, { links: { [vLog.Code]: iPhase } })
        await loadLogs()
      }
      toast(t('savedWhat', { what: t('logSettings') }))
      onClose()
    })

  const remove = () =>
    run(async () => {
      setLogs(await apiDelete(sPath))
      toast(t('trMoved', { id: vLog.Name }))
      navigate(`/p/${vProject.Code}`)
    })

  if (bAsk)
    return (
      <Modal
        sTitle={t('deleteTitle', { id: vLog.Name })}
        onClose={() => setAsk(false)}
        vFoot={
          <>
            <Button sKind="plain" onClick={() => setAsk(false)}>
              {t('back')}
            </Button>
            <Button sKind="danger" bBusy={bBusy} onClick={remove}>
              {t('delete')}
            </Button>
          </>
        }
      >
        <p>{t('logDeleteHint', { n: vLog.Total })}</p>
        <Notice>{sError}</Notice>
      </Modal>
    )

  return (
    <Modal
      bWide
      sTitle={`${t('logSettings')}: ${vLog.Name}`}
      aNeed={[[!sName.trim(), t('logName')], [aCustom.some((v) => !v.Label.trim()), t('fieldName')]]}
      onClose={onClose}
      onSubmit={save}
      vFoot={
        <>
          <Button sKind="danger" className="mr-auto" onClick={() => setAsk(true)}>
            {t('logDelete')}
          </Button>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!sName.trim() || aCustom.some((v) => !v.Label.trim())}>
            {t('save')}
          </Button>
        </>
      }
    >
      <Field sLabel={t('logName')} maxLength={40} value={sName} onChange={(e) => setName(e.target.value)} />
      {vLog.Type !== 'RISK' && <PhaseSelect iProject={vProject.ProjectId} iPhase={iPhase} onChange={setPhase} />}
      <div>
        <h3 className="form-head">{t('fieldNames')}</h3>
        <p className="mt-1.5 text-muted">{t('fieldNamesHint')}</p>
      </div>
      <div className="field-rows">
        {aBase.map((f) => (
          <div key={f.sKey}>
            <span className="text-muted">{f.sOriginal}</span>
            <input className="field-input" aria-label={`${t('fieldName')} ${f.sOriginal}`} maxLength={40} value={vLabels[f.sKey]} onChange={(e) => setLabels({ ...vLabels, [f.sKey]: e.target.value })} />
            {f.sNeed === 'M' || f.sKey === sFlow ? (
              <span className="chip chip-red justify-self-start">{t('mandatory')}</span>
            ) : (
              <label className="check">
                <input type="checkbox" checked={!aHidden.includes(f.sKey)} onChange={() => toggle(f.sKey)} />
                {t('show')}
              </label>
            )}
          </div>
        ))}
      </div>
      <div>
        <h3 className="form-head">{t('customFields')}</h3>
        <p className="mt-1.5 text-muted">{t('customFieldsHint')}</p>
      </div>
      <div className="grid gap-3">
        {aCustom.map((v) => (
          <div key={v.sId} className="custom-row">
            <input className="field-input" aria-label={t('fieldName')} placeholder={t('fieldName')} maxLength={40} value={v.Label} onChange={(e) => setOne(v.sId, { Label: e.target.value })} />
            <select className="field-input" aria-label={t('fieldType')} value={v.Type} disabled={Boolean(v.Key)} onChange={(e) => setOne(v.sId, { Type: e.target.value })}>
              {aTYPES.map(([s, sText]) => (
                <option key={s} value={s}>
                  {t(sText)}
                </option>
              ))}
            </select>
            <label className="check">
              <input type="checkbox" checked={!v.Hidden} onChange={() => setOne(v.sId, { Hidden: !v.Hidden })} />
              {t('show')}
            </label>
            <IconButton sIcon="close" sLabel={`${t('delete')} ${v.Label}`} onClick={() => setCustom((a) => a.filter((x) => x.sId !== v.sId))} />
            {v.Type === 'CHOICE' && <textarea className="field-input custom-options" rows={3} aria-label={t('options')} placeholder={t('optionsHint')} value={v.sOptions} onChange={(e) => setOne(v.sId, { sOptions: e.target.value })} />}
          </div>
        ))}
        <Button bSmall sKind="plain" className="w-fit" onClick={() => setCustom((a) => [...a, { Key: '', sId: `new${nNext.current++}`, Label: '', Type: 'LINE', sOptions: '', Hidden: false }])}>
          <Icon sName="plus" />
          {t('addField')}
        </Button>
      </div>
      <Notice>{sError}</Notice>
    </Modal>
  )
}
