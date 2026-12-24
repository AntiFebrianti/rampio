// AKTIVITAS DI LAPORAN: otomatis dari Timeline. Tim bisa menyembunyikan baris, menulis Remarks dan Next action, atau menambah baris sendiri. Timeline tidak ikut berubah.
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, IconButton } from '../../shared/ui.jsx'
import { autoRows, vSTATUS_TEXT } from './reportRows.js'

export default function RowsEditor({ vData, vContent, change }) {
  const { t } = usePrefs()
  const { aNow, aNext } = autoRows(vData)
  const aRows = [...aNow, ...aNext.filter((v) => !aNow.some((x) => x.sKey === v.sKey))]
  const vRows = vContent.Rows ?? {}
  const aExtra = vContent.Extra ?? []
  const setRow = (sKey, vNew) => change((v) => ({ ...v, Rows: { ...v.Rows, [sKey]: { ...v.Rows?.[sKey], ...vNew } } }))
  const setExtra = (sId, vNew) => change((v) => ({ ...v, Extra: v.Extra.map((x) => (x.Id === sId ? { ...x, ...vNew } : x)) }))
  const notes = (sName, v, fnSet) =>
    [['Remarks', 'Remarks'], ['NextAction', 'Next action']].map(([s, sText]) => (
      <textarea key={s} rows={s === 'Remarks' ? 2 : 1} className="field-input" aria-label={`${sText} ${sName}`} placeholder={sText} maxLength={400} value={v?.[s] ?? ''} onChange={(e) => fnSet({ [s]: e.target.value })} />
    ))

  return (
    <>
      <p className="field-hint">{t('repRowsHint')}</p>
      {aRows.map((v) => (
        <div key={v.sKey} className="report-row">
          <label className="check">
            <input type="checkbox" checked={!vRows[v.sKey]?.Hide} onChange={(e) => setRow(v.sKey, { Hide: !e.target.checked })} />
            <span className="min-w-0">
              <b className="break-words">{v.sName}</b> <span className="text-muted">{[v.sPhase, vSTATUS_TEXT[v.sStatus]].filter(Boolean).join(', ')}</span>
            </span>
          </label>
          {!vRows[v.sKey]?.Hide && notes(v.sName, vRows[v.sKey], (vNew) => setRow(v.sKey, vNew))}
        </div>
      ))}
      {aExtra.map((v) => (
        <div key={v.Id} className="report-row">
          <div className="flex gap-2">
            <input className="field-input min-w-0 flex-1" aria-label={t('repExtraName')} placeholder={t('repExtraName')} maxLength={200} value={v.Name} onChange={(e) => setExtra(v.Id, { Name: e.target.value })} />
            <IconButton sIcon="close" sLabel={`${t('delete')} ${v.Name}`} onClick={() => change((x) => ({ ...x, Extra: x.Extra.filter((y) => y.Id !== v.Id) }))} />
          </div>
          <div className="report-extra">
            <input type="date" className="field-input" aria-label={t('dateFrom')} value={v.Start} onChange={(e) => setExtra(v.Id, { Start: e.target.value, End: !v.End || v.End < e.target.value ? e.target.value : v.End })} />
            <input type="date" className="field-input" aria-label={t('dateTo')} min={v.Start} value={v.End} onChange={(e) => setExtra(v.Id, { End: e.target.value })} />
            <select className="field-input" aria-label="Status" value={v.Status} onChange={(e) => setExtra(v.Id, { Status: e.target.value })}>
              {Object.entries(vSTATUS_TEXT).map(([s, sText]) => (
                <option key={s} value={s}>
                  {sText}
                </option>
              ))}
            </select>
            <input className="field-input" aria-label="PIC" placeholder="PIC" maxLength={100} value={v.Pic} onChange={(e) => setExtra(v.Id, { Pic: e.target.value })} />
          </div>
          {notes(v.Name, v, (vNew) => setExtra(v.Id, vNew))}
        </div>
      ))}
      <Button bSmall sKind="add" className="justify-self-start" disabled={aExtra.length >= 50} onClick={() =>
          change((v) => ({ ...v, Extra: [...(v.Extra ?? []), { Id: `x${Date.now()}`, Name: '', Pic: '', Start: vData.From, End: vData.To, Status: 'DONE', Remarks: '', NextAction: '' }] }))}>
        <Icon sName="plus" />
        {t('repExtraAdd')}
      </Button>
    </>
  )
}
