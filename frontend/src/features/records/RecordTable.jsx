// =========================
// TABEL DATA: No., ID, dan judul tetap terlihat saat digeser. Klik dua kali (atau Enter) untuk mengedit sel.
// Di HP (bTap) hanya ID yang tetap terlihat, dan ketukan di baris membuka form karena sel terlalu sempit untuk mengetik.
// bSide: tabel ditukar. Field berurutan ke bawah dan setiap data menjadi satu kolom, untuk membaca atau membandingkan beberapa data.
// =========================
import { useState } from 'react'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import Icon from '../../shared/Icon.jsx'
import HeadCell from '../../shared/table/HeadCell.jsx'
import { dateLimits } from './dateRules.js'
import EditCell from './EditCell.jsx'
import { isNeeded } from './kinds.js'
import { whoEdits } from './whoEdits.js'
import SimLink from './SimLink.jsx'
import Value from './Value.jsx'

const vPIN = { Id: 'pin-1', Title: 'pin-2' }

export default function RecordTable({ bTap, bSide, aFields, vTable, canWrite, fieldFor, aEditing, getOptions, onFilter, onOpen, onPictures, onCell, onSave }) {
  const { t } = usePrefs()
  const [vCell, setCell] = useState(null) // { iRow, sKey } sel yang sedang diedit

  function start(pRow, f) {
    if (!canWrite(f, pRow)) return
    if (f.sType === 'steps' || f.sType === 'issue' || f.sType === 'source') return onOpen(pRow)
    setCell({ iRow: pRow.RowId, sKey: f.sKey })
    onCell(pRow.RowId, f.sKey)
  }

  // Tombol di dalam baris tidak ikut dihitung sebagai ketukan baris
  function pick(pEvent, pAction, pRow) {
    pEvent.stopPropagation()
    pAction(pRow)
  }

  function stop() {
    setCell(null)
    onCell(null)
  }

  async function save(pRow, f, sValue) {
    const sError = await onSave(pRow, { [f.sKey]: sValue })
    if (!sError) stop()
    return sError
  }

  function idOf(v) {
    const sText = aFields.find((f) => f.sKey === 'Id').get(v)
    return (
      <>
        <button type="button" className="link" onClick={(e) => pick(e, onOpen, v)}>
          {sText}
        </button>
        {v.Files > 0 && (
          <button type="button" className="pic-count" title={t('picCount', { n: v.Files })} aria-label={`${sText}: ${t('picCount', { n: v.Files })}`} onClick={(e) => pick(e, onPictures, v)}>
            <Icon sName="image" />
            {v.Files}
          </button>
        )}
        {whoEdits(aEditing, v, aFields).map(([sName, sField]) => (
          <small key={`${sName}|${sField}`} className="whitespace-normal">
            {t('isEditing', { name: sName })}
            {sField && `: ${sField}`}
          </small>
        ))}
      </>
    )
  }

  // Bila kolom Expected Result tidak tampil (List Issue), link simulasi menempel di Description
  const sSimAt = aFields.some((f) => f.sKey === 'Expected') ? 'Expected' : 'Description'

  const isBusy = (v) => aEditing.some((x) => x.RowId === v.RowId)

  function cell(v, f) {
    const sText = f.get(v)
    const bOn = vCell?.iRow === v.RowId && vCell.sKey === f.sKey
    const vOther = aEditing.find((x) => x.RowId === v.RowId && x.Field === f.sKey)
    const bWrite = !bTap && canWrite(f, v)
    return (
      <td
        key={bSide ? v.RowId : f.sKey}
        className={`${bSide ? '' : (vPIN[f.sKey] ?? '')} ${isNeeded(f, v) && !sText ? 'is-needed' : ''} ${vOther ? 'is-locked' : ''} ${bWrite ? 'can-edit' : ''}`}
        style={bSide ? undefined : { minWidth: f.nWidth }}
        tabIndex={bWrite && !bOn ? 0 : undefined}
        onClick={bSide && bTap ? () => onOpen(v) : undefined}
        onDoubleClick={bOn ? undefined : () => start(v, f)}
        onKeyDown={bOn ? undefined : (e) => e.key === 'Enter' && start(v, f)}
      >
        {vOther && <small>{t('isEditing', { name: vOther.User })}</small>}
        {bOn ? (
          <EditCell vField={fieldFor(f, v)} sValue={v[f.sKey]} aOptions={f.sType === 'combo' || f.sType === 'multi' ? getOptions(f, v) : []} vLimits={f.sType === 'date' ? dateLimits(aFields, f.sKey, v) : undefined} onSave={(s) => save(v, f, s)} onCancel={stop} />
        ) : (
          <div className="grid-text">
            <Value vField={f} sValue={sText} />
          </div>
        )}
        {f.sKey === sSimAt && <SimLink sUrl={v.Simulation} />}
      </td>
    )
  }

  const head = (f, sClass) => <HeadCell key={f.sKey} vColumn={f} vTable={vTable} onFilter={onFilter} className={sClass} />

  if (bSide)
    return (
      <div className="grid-box is-side" tabIndex={0} role="region" aria-label="Table">
        <table className="grid-table">
          <thead>
            <tr>
              {head(aFields.find((f) => f.sKey === 'Id'))}
              {vTable.aShown.map((v) => (
                <th key={v.RowId} scope="col" className={isBusy(v) ? 'is-locked' : ''}>
                  {idOf(v)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {aFields
              .filter((f) => f.sKey !== 'Id')
              .map((f) => (
                <tr key={f.sKey}>
                  {head(f)}
                  {vTable.aShown.map((v) => cell(v, f))}
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    )

  return (
    <div className="grid-box" tabIndex={0} role="region" aria-label="Table">
      <table className="grid-table">
        <thead>
          <tr>
            <th className="pin-0">No.</th>
            {aFields.map((f) => head(f, vPIN[f.sKey]))}
          </tr>
        </thead>
        <tbody>
          {vTable.aShown.map((v, i) => (
            <tr key={v.RowId} onClick={bTap ? () => onOpen(v) : undefined}>
              <td className="pin-0 text-muted">{vTable.iFrom + i + 1}</td>
              {aFields.map((f) =>
                f.sKey === 'Id' ? (
                  <td key={f.sKey} className={`pin-1 ${isBusy(v) ? 'is-locked' : ''}`}>
                    {idOf(v)}
                  </td>
                ) : (
                  cell(v, f)
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
