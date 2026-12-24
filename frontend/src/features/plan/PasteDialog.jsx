// =========================
// TEMPEL DARI EXCEL (Manage): tempel -> diperiksa -> disimpan. Hanya menambah, tidak mengubah yang sudah ada.
// =========================
import { useMemo, useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { aFIELDS, dateOrder, findColumns, readCells, readRows, toPhases } from './paste.js'
import { shortDate } from './workdays.js'

const aTYPES = ['PHASE', 'ACT', 'MILE', 'SKIP']
const aSHOWN = aFIELDS.filter((s) => s !== 'Level')

export default function PasteDialog({ sPath, vPlan, onSaved, onClose }) {
  const { t, sLang } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sText, setText] = useState('')
  const [vPick, setPick] = useState({}) // kolom yang dibetulkan user
  const [sOrder, setOrder] = useState('') // DMY | MDY, kosong = tebakan
  const [vFix, setFix] = useState({}) // nKey: { sType, Doc, Sign }
  const [sFirst, setFirst] = useState('')

  const aCells = useMemo(() => (sText.trim() ? readCells(sText) : []), [sText])
  const vHead = useMemo(() => (aCells.length ? findColumns(aCells) : { nHead: -1, vCols: {} }), [aCells])
  const vCols = { ...vHead.vCols, ...vPick }
  const vOrder = dateOrder(aCells, vCols)
  const bDayFirst = sOrder ? sOrder === 'DMY' : vOrder.bDayFirst
  const aRows = aCells.length ? readRows(aCells, { nHead: vHead.nHead, vCols }, bDayFirst, vPlan.Settings.Start).map((v) => ({ ...v, ...vFix[v.nKey] })) : []
  const { aPhases, bNoPhase } = toPhases(aRows, sFirst, vPlan.Settings.Start, vPlan.Phases)
  const nWide = Math.max(0, ...aCells.map((a) => a.length))
  const nActs = aPhases.reduce((n, p) => n + p.activities.length, 0)
  const aBad = aRows.filter((v) => v.sBad && v.sType !== 'SKIP')
  const aGuess = aPhases.filter((p) => p.bGuess)
  const aTested = vPlan.Phases.filter((x) => x.Mode === 'LOG' && aPhases.some((p) => p.activities.some((a) => !a.milestone) && p.name.toLowerCase() === x.Name.toLowerCase()))
  const bLoose = aRows.find((v) => v.sType !== 'SKIP')?.sType !== 'PHASE' && aRows.some((v) => v.sType !== 'SKIP')

  function paste(s) {
    setText(s)
    setPick({})
    setOrder('')
    setFix({})
  }
  const fix = (nKey, vNew) => setFix((x) => ({ ...x, [nKey]: { ...x[nKey], ...vNew } }))
  const column = (s, i) => {
    setPick((x) => ({ ...x, [s]: i }))
    setFix({})
  }

  const submit = () =>
    run(async () => {
      const vNew = await apiPost(`${sPath}/paste`, { phases: aPhases.map(({ name, start, end, progress, activities }) => ({ name, start, end, progress, activities })) })
      onSaved(vNew, aPhases.flatMap((p) => p.activities.map((a) => a.pic)).join(','))
      const { Phases, Activities, Skipped } = vNew.Pasted
      toast(`${t('pasteDone', { a: Phases, b: Activities })}${Skipped ? ` ${t('pasteSkipped', { n: Skipped })}` : ''}`, Phases + Activities ? 'ok' : 'warn')
      onClose()
    })

  return (
    <Modal
      bWide
      sTitle={t('pasteExcel')}
      onClose={onClose}
      onSubmit={submit}
      vFoot={
        <>
          {aRows.length > 0 && (
            <Button sKind="plain" className="mr-auto" onClick={() => paste('')}>
              {t('pasteAgain')}
            </Button>
          )}
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!aPhases.length}>
            {aPhases.length ? t('pasteSave', { a: aPhases.filter((p) => !p.bHave).length, b: nActs }) : t('save')}
          </Button>
        </>
      }
    >
      {!aRows.length && (
        <div className="field">
          <label htmlFor="paste-text">{t('pasteLabel')}</label>
          <textarea id="paste-text" rows={8} className="field-input" value={sText} onChange={(e) => paste(e.target.value)} />
          <p className="field-hint">{t('pasteHint')}</p>
        </div>
      )}
      {aRows.length > 0 && (
        <>
          <details className="paste-cols" open={vHead.nHead < 0 || !('Start' in vCols)}>
            <summary>{t('pasteColumns')}</summary>
            <div className="paste-grid">
              {aSHOWN.map((s) => (
                <Select key={s} sLabel={t(`paste${s}`)} value={vCols[s] ?? -1} onChange={(e) => column(s, Number(e.target.value))}>
                  <option value={-1}>–</option>
                  {Array.from({ length: nWide }, (_, i) => (
                    <option key={i} value={i}>
                      {(vHead.nHead >= 0 && aCells[vHead.nHead][i]?.trim().slice(0, 40)) || t('columnNo', { n: i + 1 })}
                    </option>
                  ))}
                </Select>
              ))}
            </div>
          </details>
          {vOrder.bNumeric && !vOrder.bSure && (
            <Select sLabel={t('dateOrder')} sHint={t('dateOrderHint')} value={bDayFirst ? 'DMY' : 'MDY'} onChange={(e) => setOrder(e.target.value)}>
              <option value="DMY">{t('orderDMY')}</option>
              <option value="MDY">{t('orderMDY')}</option>
            </Select>
          )}
          {bLoose && (
            <Select sLabel={t('pasteFirst')} sHint={t('pasteFirstHint')} value={sFirst} onChange={(e) => setFirst(e.target.value)}>
              <option value="">{t('choose')}</option>
              {vPlan.Phases.map((p) => (
                <option key={p.PhaseId}>{p.Name}</option>
              ))}
            </Select>
          )}
          {bNoPhase && <Notice sType="warn">{t('pasteNoPhase')}</Notice>}
          {aBad.length > 0 && <Notice sType="warn">{t('pasteBad', { n: aBad.length })}</Notice>}
          {aGuess.length > 0 && <Notice sType="warn">{t('pasteGuess', { names: aGuess.map((p) => p.name).join(', ') })}</Notice>}
          {aTested.length > 0 && <Notice sType="warn">{t('actsOverLog', { phase: aTested.map((p) => p.Name).join(', ') })}</Notice>}
          <div className="paste-box" tabIndex={0} role="region" aria-label={t('pasteCheck')}>
            <table className="paste-table">
              <thead>
                <tr>
                  <th>{t('pasteType')}</th>
                  <th>{t('pasteName')}</th>
                  <th>{t('startDate')}</th>
                  <th>{t('endDate')}</th>
                  <th>PIC</th>
                  <th>Progress</th>
                  <th>{t('isDoc')}</th>
                  <th>Sign-off</th>
                </tr>
              </thead>
              <tbody>
                {aRows.map((v) => {
                  const vPhase = v.sType === 'PHASE' && aPhases.find((p) => p.name.toLowerCase() === v.Name.toLowerCase())
                  const [sStart, sEnd] = vPhase ? [vPhase.start, vPhase.end] : [v.Start, v.sType === 'MILE' ? v.Start : v.End]
                  const day = (s) => (s ? shortDate(s, sLang, true) : t('noDateShort'))
                  return (
                    <tr key={v.nKey} className={`is-${v.sType}`}>
                      <td>
                        <select className="field-input" aria-label={`${t('pasteType')} ${v.Name}`} value={v.sType} onChange={(e) => fix(v.nKey, { sType: e.target.value })}>
                          {aTYPES.map((s) => (
                            <option key={s} value={s}>
                              {t(`type${s}`)}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="is-name">
                        {v.Name}
                        {vPhase?.bHave && <small>{t('pasteHave')}</small>}
                        {v.sBad && <small className="text-danger">{v.sBad === 'ORDER' ? t('pasteOrder') : t('pasteUnread', { text: v.sBad })}</small>}
                      </td>
                      <td>{day(sStart)}</td>
                      <td>{day(sEnd)}</td>
                      <td>{v.Pic}</td>
                      <td>{v.sType === 'PHASE' && vPhase?.activities.length ? '' : v.sType === 'MILE' ? (v.Progress >= 100 ? '100%' : '0%') : `${v.Progress}%`}</td>
                      {['Doc', 'Sign'].map((s) => (
                        <td key={s} className="text-center">
                          {(v.sType === 'ACT' || v.sType === 'MILE') && <input type="checkbox" aria-label={`${s === 'Doc' ? t('isDoc') : 'Sign-off'} ${v.Name}`} checked={v[s]} onChange={(e) => fix(v.nKey, { [s]: e.target.checked })} />}
                        </td>
                      ))}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <p className="text-muted">{t('pasteOnlyAdd')}</p>
        </>
      )}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
