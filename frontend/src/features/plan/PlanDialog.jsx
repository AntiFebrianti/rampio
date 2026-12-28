// =========================
// PENGATURAN RENCANA (Manage): client, tanggal, hari kerja, libur, dan cara hitung persen.
// Pertama kali: sekaligus menyusun fase awal dari jumlah harinya.
// =========================
import { useEffect, useState } from 'react'
import { apiDelete, apiFetch, apiPost, apiPut } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, IconButton, Notice, Select } from '../../shared/ui.jsx'
import Icon from '../../shared/Icon.jsx'
import useAction from '../../shared/useAction.js'
import { isDate, makeCalendar, shortDate, spanProblem, toDay, toIso } from './workdays.js'

const aMETHODS = ['DAYS', 'AVERAGE', 'MANUAL']
const vNEW = { SIT: ['SIT', 'SIT'], UAT_INT: ['UAT Internal', 'UAT'], UAT_EXT: ['UAT External', 'ISS'] } // jenis: [tulisan, kode]. Sama dengan vFIRST_LOGS di backend
let iKey = 0
const withKey = (v) => ({ ...v, iKey: ++iKey }) // supaya baris yang dihapus di tengah tidak menukar isian

// Tanggal tiap fase bila dijalankan berurutan
function layOut(vCal, sStart, aPhases) {
  let nNext = toDay(sStart)
  return aPhases.map((v) => {
    const nDays = Number(v.sDays)
    if (!Number.isInteger(nDays) || nDays < 1 || nDays > 1000) return null
    const nFrom = vCal.snap(nNext)
    const nTo = vCal.finish(nFrom, nDays)
    nNext = nTo + 1
    return [toIso(nFrom), toIso(nTo)]
  })
}

export default function PlanDialog({ sPath, vSettings, sToday, aLogs, bSkip, onPaste, onSaved, onClose }) {
  const { t, sLang } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run, runLoad } = useAction()
  const bFirst = !vSettings
  const [bPaste, setPaste] = useState(false) // fasenya ditempel dari Excel setelah ini
  const [v, setV] = useState(vSettings ?? { Client: '', ClientLabel: '', Start: sToday, End: '', Workdays: [0, 1, 2, 3, 4], Method: 'DAYS', Ver: 0 })
  const [aOff, setOff] = useState((vSettings?.Holidays ?? []).map(withKey))
  const [aList, setPhases] = useState([])
  const [aTemplates, setTemplates] = useState([])
  const [sTemplate, setTemplate] = useState('')
  const [sSaveAs, setSaveAs] = useState(null) // nama template yang akan disimpan, null = tertutup
  const vTemplate = aTemplates.find((x) => x.Id === sTemplate)

  // Fase dari template. Log yang jenisnya sama langsung dihubungkan, satu log untuk satu fase.
  function fill(pTemplate) {
    const aUsed = []
    setTemplate(pTemplate.Id)
    setPhases(
      pTemplate.Phases.map((p) => {
        const vLog = p.LogType && aLogs.find((x) => !aUsed.includes(x.Code) && (x.Type === p.LogType || (p.LogType === 'UAT_INT' && x.Type === 'UAT_EXT')))
        if (vLog) aUsed.push(vLog.Code)
        return withKey({ sName: p.Name, sGroup: p.Group, sDays: String(p.Days), sLog: vLog?.Code ?? '' })
      }),
    )
  }
  useEffect(() => {
    if (!bFirst) return
    runLoad(async () => {
      const a = await apiFetch(`${sPath}/templates`)
      setTemplates(a)
      fill(a[0])
    })
    // Hanya sekali saat dibuka, supaya isian yang sudah diubah tidak tertimpa
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  const dropTemplate = () =>
    run(async () => {
      const a = await apiDelete(`${sPath}/templates/${sTemplate}`)
      toast(t('deleted', { id: vTemplate.Name }))
      setTemplates(a)
      setTemplate('') // isi yang sudah ada di layar tetap
    })
  const saveTemplate = () =>
    run(async () => {
      await apiPost(`${sPath}/templates`, { name: sSaveAs })
      toast(t('savedWhat', { what: sSaveAs.trim() }))
      setSaveAs(null)
    })
  const set = (vNew) => setV((x) => ({ ...x, ...vNew }))
  const change = (fnSet, i, vNew) => fnSet((a) => a.map((x, n) => (n === i ? { ...x, ...vNew } : x)))
  const drop = (fnSet, i) => fnSet((a) => a.filter((_, n) => n !== i))

  const aPhases = bPaste ? [] : aList
  const taken = (sLog, i) => aPhases.some((x, n) => n !== i && x.sLog === sLog)
  const vCal = makeCalendar({ Workdays: v.Workdays, Holidays: aOff })
  const bCanCount = bFirst && isDate(v.Start) && v.Workdays.length > 0
  const aDates = bCanCount ? layOut(vCal, v.Start, aPhases) : []
  const sLast = aDates.at(-1)?.[1]
  const bRowsOk = aPhases.every((x) => x.sName.trim()) && (!bFirst || !bCanCount || aDates.every(Boolean))
  const bOffOk = aOff.every((x) => isDate(x.From) && isDate(x.To) && x.To >= x.From)
  const bOk = isDate(v.Start) && isDate(v.End) && v.End >= v.Start && v.Workdays.length > 0 && bOffOk && bRowsOk

  const sWrong = spanProblem(v.Start, v.End)

  const submit = () =>
    run(async () => {
      onSaved(
        await apiPut(`${sPath}/settings`, {
        client: v.Client, clientLabel: v.ClientLabel, start: v.Start, end: v.End, workdays: v.Workdays, method: v.Method, ver: v.Ver,
        holidays: aOff.map((x) => ({ from: x.From, to: x.To, name: x.Name })), phases: bFirst ? aPhases.map((x) => ({ name: x.sName, days: Number(x.sDays), log: x.sLog, group: x.sGroup })) : [],
        }),
      )
      toast(t('savedWhat', { what: 'Timeline' }))
      onClose()
      if (bPaste) onPaste()
    })

  return (
    <Modal
      bWide
      sTitle={t(bFirst ? 'planCreate' : 'planSettings')}
      aNeed={[[!v.Start, t('projectStart')], [!v.End, t('projectEnd')], [!v.Workdays.length, t('workdays')], [!bOffOk, t('holidays')], [!bRowsOk, t('firstPhases')]]}
      onClose={onClose}
      onSubmit={submit}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t(bSkip ? 'later' : 'cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!bOk}>
            {t(bFirst ? 'planCreate' : 'save')}
          </Button>
        </>
      }
    >
      <div className="plan-form">
        <Field sLabel={t('clientName')} maxLength={80} value={v.Client} onChange={(e) => set({ Client: e.target.value })} />
        <Field sLabel={t('clientLabel')} sHint={t('clientLabelHint')} maxLength={20} placeholder="ABC" value={v.ClientLabel} onChange={(e) => set({ ClientLabel: e.target.value })} />
        <Field sLabel={t('projectStart')} type="date" value={v.Start} onChange={(e) => set({ Start: e.target.value })} />
        <Field sLabel={t('projectEnd')} type="date" min={v.Start} value={v.End} onChange={(e) => set({ End: e.target.value })} />
      </div>
      {sWrong && <Notice>{t(sWrong)}</Notice>}
      <div className="field">
        <span className="plan-label">{t('workdays')}</span>
        <div className="flex flex-wrap gap-x-4 gap-y-2">
          {t('dayNames').split(',').map((s, n) => (
            <label key={s} className="check">
              <input type="checkbox" checked={v.Workdays.includes(n)} onChange={() => set({ Workdays: v.Workdays.includes(n) ? v.Workdays.filter((x) => x !== n) : [...v.Workdays, n].sort() })} />
              {s}
            </label>
          ))}
        </div>
      </div>
      <div className="field">
        <span className="plan-label">{t('holidays')}</span>
        {aOff.map((x, i) => (
          <div key={x.iKey} className="plan-off">
            <input type="date" className="field-input" aria-label={t('dateFrom')} value={x.From} onChange={(e) => change(setOff, i, { From: e.target.value, To: !x.To || x.To < e.target.value ? e.target.value : x.To })} />
            <input type="date" className="field-input" aria-label={t('dateTo')} min={x.From} value={x.To} onChange={(e) => change(setOff, i, { To: e.target.value })} />
            <input className="field-input" aria-label={t('holidayName')} placeholder={t('holidayName')} maxLength={60} value={x.Name} onChange={(e) => change(setOff, i, { Name: e.target.value })} />
            <IconButton sIcon="close" sLabel={`${t('delete')} ${x.Name}`} onClick={() => drop(setOff, i)} />
          </div>
        ))}
        <Button bSmall sKind="add" className="justify-self-start" onClick={() => setOff([...aOff, withKey({ From: '', To: '', Name: '' })])}>
          <Icon sName="plus" />
          {t('holidayAdd')}
        </Button>
        {!bFirst && <p className="field-hint">{t('holidayHint')}</p>}
      </div>
      <Select sLabel={t('method')} sHint={t(`method${v.Method}Hint`)} value={v.Method} onChange={(e) => set({ Method: e.target.value })}>
        {aMETHODS.map((s) => (
          <option key={s} value={s}>
            {t(`method${s}`)}
          </option>
        ))}
      </Select>
      {bFirst && (
        <div className="field">
          <span className="plan-label">{t('firstPhases')}</span>
          <p className="field-hint">{t('firstPhasesHint')}</p>
          <label className="check">
            <input type="checkbox" checked={bPaste} onChange={(e) => setPaste(e.target.checked)} />
            <span>
              {t('pasteInstead')}
              <span className="block text-muted">{t('pasteInsteadHint')}</span>
            </span>
          </label>
          {!bPaste && aTemplates.length > 0 && (
            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-0 flex-1 basis-60">
                <Select sLabel="Template" value={sTemplate} onChange={(e) => fill(aTemplates.find((x) => x.Id === e.target.value))}>
                  {aTemplates.map((x) => (
                    <option key={x.Id} value={x.Id}>
                      {x.Name} ({t('phaseCount', { n: x.Phases.length })})
                    </option>
                  ))}
                </Select>
              </div>
              {vTemplate?.Mine && (
                <Button sKind="danger" disabled={bBusy} onClick={dropTemplate}>
                  {t('templateDelete')}
                </Button>
              )}
            </div>
          )}
          {aPhases.length > 0 && (
            <div className="plan-first is-head" aria-hidden="true">
              <span>{t('phaseGroup')}</span>
              <span>{t('phaseName')}</span>
              <span className="first-letter:uppercase">{t('days')}</span>
              <span>Log</span>
              <span>{t('date')}</span>
              <span className="w-10" />
            </div>
          )}
          {aPhases.map((x, i) => (
            <div key={x.iKey} className="plan-first">
              <input className="field-input" aria-label={`${t('phaseGroup')} ${x.sName}`} placeholder={t('phaseGroup')} maxLength={60} value={x.sGroup} onChange={(e) => change(setPhases, i, { sGroup: e.target.value })} />
              <input className="field-input" aria-label={t('phaseName')} maxLength={100} value={x.sName} onChange={(e) => change(setPhases, i, { sName: e.target.value })} />
              <input className="field-input" aria-label={`${t('workdaysCount')} ${x.sName}`} inputMode="numeric" maxLength={4} aria-invalid={bCanCount && !aDates[i]} value={x.sDays} onChange={(e) => change(setPhases, i, { sDays: e.target.value })} />
              <select className="field-input" aria-label={`Log ${x.sName}`} value={x.sLog} onChange={(e) => change(setPhases, i, { sLog: e.target.value })}>
                <option value="">{t('logNone')}</option>
                {aLogs.map((l) => (
                  <option key={l.Code} value={l.Code} disabled={taken(l.Code, i)}>
                    {l.Name}
                  </option>
                ))}
                {Object.entries(vNEW)
                  .filter(([, [, sCode]]) => !aLogs.some((l) => l.Code === sCode))
                  .map(([s, [sText]]) => (
                    <option key={s} value={`+${s}`} disabled={taken(`+${s}`, i)}>
                      {t('logMake', { name: sText })}
                    </option>
                  ))}
              </select>
              <span className="text-muted">{aDates[i] ? `${shortDate(aDates[i][0], sLang)} – ${shortDate(aDates[i][1], sLang)}` : t('days')}</span>
              <IconButton sIcon="close" sLabel={`${t('delete')} ${x.sName}`} onClick={() => drop(setPhases, i)} />
            </div>
          ))}
          {!bPaste && <Button bSmall sKind="add" className="justify-self-start" onClick={() => setPhases([...aList, withKey({ sName: '', sGroup: '', sDays: '5', sLog: '' })])}>
            <Icon sName="plus" />
            {t('phase')}
          </Button>}
          {sLast && isDate(v.End) && !sWrong && <Notice sType={sLast > v.End ? 'warn' : 'info'}>{t(sLast > v.End ? 'firstOver' : 'firstFits', { last: shortDate(sLast, sLang, true), end: shortDate(v.End, sLang, true) })}</Notice>}
          {sLast && !v.End && (
            <Button bSmall sKind="plain" className="justify-self-start" onClick={() => set({ End: sLast })}>
              {t('useLast', { date: shortDate(sLast, sLang, true) })}
            </Button>
          )}
        </div>
      )}
      {!bFirst && (
        <div className="field">
          <span className="plan-label">Template</span>
          <p className="field-hint">{t('templateHint')}</p>
          {sSaveAs === null ? (
            <Button bSmall sKind="plain" className="justify-self-start" onClick={() => setSaveAs('')}>
              {t('templateSave')}
            </Button>
          ) : (
            <div className="flex flex-wrap gap-2">
              <input className="field-input min-w-0 flex-1 basis-52" aria-label={t('templateName')} placeholder={t('templateName')} maxLength={60} value={sSaveAs} onChange={(e) => setSaveAs(e.target.value)} />
              <Button disabled={bBusy || !sSaveAs.trim()} onClick={saveTemplate}>
                {t('templateSave')}
              </Button>
            </div>
          )}
        </div>
      )}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
