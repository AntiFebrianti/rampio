// Langkah 2: kolom Excel mana untuk field mana. Kolom yang tidak diambil selalu disebutkan, supaya tidak ada data yang hilang tanpa diketahui.
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Notice, Select } from '../../shared/ui.jsx'
import FieldInput from '../records/FieldInput.jsx'
import { unusedColumns, usedColumns } from './sheet.js'

export default function ImportMap({ vFile, aSheets, vSheet, aFields: aAll, vMap, setMap, bTest, bManage, bAdjust, vAdjust, setAdjust, aNewCols, setNewCols, nLeft, vDefaults, setDefaults, getOptions, bBusy, onSheet, onHeader }) {
  const { t } = usePrefs()
  const aFields = aAll.filter((f) => f.sType || f.sKey === 'Id')
  const nameOf = (i) => vSheet.Headers[i] || t('columnNo', { n: i + 1 })
  const aColumns = usedColumns(vSheet)
  const aUnused = unusedColumns(vSheet, vMap)
  // Judul yang berulang-ulang menandakan daftar temuan, bukan daftar skenario
  const aTitles = vMap.Title === undefined ? [] : vSheet.Rows.map((v) => v.Cells[vMap.Title]).filter(Boolean)
  const nTitles = new Set(aTitles).size
  const sample = (i) => vSheet.Rows.find((v) => v.Cells[i])?.Cells[i] ?? ''

  function pick(sKey, sValue) {
    const vNew = { ...vMap }
    if (sValue === '') delete vNew[sKey]
    else {
      for (const s of Object.keys(vNew)) if (vNew[s] === Number(sValue)) delete vNew[s] // satu kolom untuk satu field
      vNew[sKey] = Number(sValue)
    }
    setMap(vNew)
  }

  return (
    <>
      <div className="grid gap-4 md:grid-cols-2">
        <Select sLabel={t('importSheet')} value={vSheet.Name} disabled={bBusy} onChange={(e) => onSheet(e.target.value)}>
          {aSheets.map((v) => (
            <option key={v.Name} value={v.Name}>
              {v.Name} ({t('rowCount', { n: v.Rows.length })})
            </option>
          ))}
        </Select>
        <Select sLabel={t('importHeader')} value={vSheet.Header} disabled={bBusy} onChange={(e) => onHeader(e.target.value)}>
          {vSheet.Top.map((v) => (
            <option key={v.No} value={v.No}>
              {v.No}: {v.Text}
            </option>
          ))}
        </Select>
      </div>
      {vSheet.Cut && <Notice>{t('importCut', { n: vSheet.Rows.length })}</Notice>}
      {bTest && aTitles.length >= 10 && nTitles < aTitles.length * 0.6 && <Notice>{t('looksLikeIssues', { a: aTitles.length, b: nTitles })}</Notice>}
      {vFile.nPictures > 0 && <Notice sType="info">{t('importPictures', { n: vFile.nPictures })}</Notice>}
      {bAdjust && (
        <section className="pairs">
          <b>{t('adjustTitle')}</b>
          <p className="text-muted">{t('adjustHint')}</p>
          {[['bRename', 'adjustRename'], ['bHide', 'adjustHide']].map(([sKey, sText]) => (
            <label key={sKey} className="check">
              <input type="checkbox" checked={vAdjust[sKey]} onChange={() => setAdjust({ ...vAdjust, [sKey]: !vAdjust[sKey] })} />
              {t(sText)}
            </label>
          ))}
        </section>
      )}
      <div className="map-list">
        <div className="map-head">
          <span>{t('mapField')}</span>
          <span>{t('mapColumn')}</span>
          <span>{t('mapSample')}</span>
        </div>
        {aFields.map((f) => {
          const i = vMap[f.sKey]
          const bNeed = f.sNeed === 'M'
          // Nilai pengganti hanya ditawarkan bila field wajib ini memang ada yang kosong. Judul harus selalu dari Excel.
          const bDefault = bNeed && f.sKey !== 'Title' && (i === undefined || vSheet.Rows.some((v) => !v.Cells[i]))
          return (
            <div key={f.sKey}>
              <span className="font-semibold">
                {f.sLabel} {bNeed && <span className="text-danger">*</span>}
              </span>
              <select className="field-input" aria-label={f.sLabel} value={i ?? ''} onChange={(e) => pick(f.sKey, e.target.value)}>
                <option value="">{t('mapNone')}</option>
                {aColumns.map((n) => (
                  <option key={n} value={n}>
                    {nameOf(n)}
                  </option>
                ))}
              </select>
              <span className="min-w-0">
                {i !== undefined && <span className="map-sample">{sample(i)}</span>}
                {bDefault && (
                  <span className="block" title={t('mapDefaultHint')}>
                    <FieldInput vField={{ ...f, sType: ['steps', 'text'].includes(f.sType) ? 'line' : f.sType, sNeed: 'O', bAuto: false }} sValue={vDefaults[f.sKey] ?? ''} onChange={(s) => setDefaults({ ...vDefaults, [f.sKey]: s })} aOptions={f.sType === 'combo' || f.sType === 'multi' ? getOptions(f, vDefaults) : []} />
                    <small className="field-hint">{t('mapDefault')}</small>
                  </span>
                )}
              </span>
            </div>
          )
        })}
      </div>
      {aUnused.length > 0 && (
        <section className="pairs">
          <b>{t('mapUnused')}</b>
          <p className="text-muted">{t(bManage ? 'newFieldHint' : 'newFieldAsk')}</p>
          {aUnused.map((i) => (
            <label key={i} className="check">
              {bManage && <input type="checkbox" checked={aNewCols.includes(i)} disabled={!aNewCols.includes(i) && nLeft < 1} onChange={() => setNewCols(aNewCols.includes(i) ? aNewCols.filter((n) => n !== i) : [...aNewCols, i])} />}
              <span className="min-w-0 flex-1 truncate">
                <b>{nameOf(i)}</b> <span className="text-muted">{sample(i)}</span>
              </span>
            </label>
          ))}
          {bManage && nLeft < 1 && <p className="text-muted">{t('newFieldFull')}</p>}
        </section>
      )}
    </>
  )
}
