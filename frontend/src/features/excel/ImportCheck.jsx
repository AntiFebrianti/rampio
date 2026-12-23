// Langkah 3: apa yang akan terjadi pada setiap baris. Dobel dan bentrok dilewati, kecuali dicentang.
import { useState } from 'react'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button } from '../../shared/ui.jsx'
import FieldInput from '../records/FieldInput.jsx'

const aSTATES = [
  ['NEW', 'stateNew', 'green'],
  ['UPDATE', 'stateUpdate', 'blue'],
  ['CONFLICT', 'stateConflict', 'orange'],
  ['DUPLICATE', 'stateDuplicate', 'yellow'],
  ['ERROR', 'stateError', 'red'],
  ['SAME', 'stateSame', 'gray'],
]
const vHINT = { CONFLICT: 'conflictHint', DUPLICATE: 'duplicateHint', ERROR: 'errorHint', SAME: 'sameHint' }
const nSHOW = 50

export default function ImportCheck({ vCheck, vPairs, aForce, setForce, bBusy, bOwn, aFields, vDefaults, getOptions, onApply }) {
  const { t } = usePrefs()
  const count = (s) => vCheck.Rows.filter((v) => v.State === s).length
  const aShown = aSTATES.filter(([s]) => count(s) > 0)
  // Yang perlu perhatian ditampilkan lebih dulu
  const [sPicked, setPicked] = useState(() => ['ERROR', 'CONFLICT', 'DUPLICATE'].find((s) => count(s) > 0) ?? aShown[0]?.[0])
  const sTab = count(sPicked) ? sPicked : aShown[0]?.[0]
  const [nMore, setMore] = useState(nSHOW)
  const aRows = vCheck.Rows.filter((v) => v.State === sTab)
  const bAsk = sTab === 'CONFLICT' || sTab === 'DUPLICATE'
  const aNos = aRows.map((v) => v.No)
  const bAll = bAsk && aNos.every((n) => aForce.includes(n))
  const aNear = vCheck.Added.filter((v) => v.Near)

  return (
    <>
      <Fixes
        key={JSON.stringify([vPairs, vDefaults])}
        aValues={vCheck.Values.filter((v) => v.To === null || !bOwn)}
        aMissing={vCheck.Missing.filter((v) => v.Key !== 'Title').map((v) => ({ ...v, vField: aFields.find((f) => f.sKey === v.Key) })).filter((v) => v.vField)}
        {...{ vPairs, vDefaults, bBusy, getOptions, onApply }}
      />
      <div className="flex flex-wrap gap-2" role="tablist">
        {aShown.map(([s, sText, sColor]) => (
          <button key={s} type="button" role="tab" aria-selected={sTab === s} className="state-tab" onClick={() => { setPicked(s); setMore(nSHOW) }}>
            <span className={`chip chip-${sColor}`}>{count(s)}</span> {t(sText)}
          </button>
        ))}
      </div>
      {vHINT[sTab] && <p className="text-muted">{t(vHINT[sTab])}</p>}
      {bAsk && (
        <label className="check font-semibold">
          <input type="checkbox" checked={bAll} onChange={() => setForce(bAll ? aForce.filter((n) => !aNos.includes(n)) : [...new Set([...aForce, ...aNos])])} />
          {t(sTab === 'CONFLICT' ? 'overwriteAll' : 'createAll', { n: aRows.length })}
        </label>
      )}
      <ul className="import-rows">
        {aRows.slice(0, nMore).map((v) => (
          <li key={v.No}>
            {bAsk ? (
              <label className="flex items-start gap-2">
                <input type="checkbox" checked={aForce.includes(v.No)} onChange={() => setForce(aForce.includes(v.No) ? aForce.filter((n) => n !== v.No) : [...aForce, v.No])} />
                <span className="text-muted">{t('rowNo', { n: v.No })}</span>
              </label>
            ) : (
              <span className="text-muted">{t('rowNo', { n: v.No })}</span>
            )}
            <span className="min-w-0">
              {v.Id && v.State !== 'ERROR' && <b className="text-primary">{v.Id} </b>}
              <b className="break-words">{v.Title || '-'}</b>
              {v.Errors.map((s) => (
                <span key={s} className="block text-danger">
                  {s}
                </span>
              ))}
              {v.Notes.map((s) => (
                <span key={s} className="block text-muted">
                  {s}
                </span>
              ))}
              {v.Changes.map((c) => (
                <span key={c.Field} className="block break-words">
                  {c.Field}: <s className="text-muted">{c.Old || '-'}</s> → {c.New || '-'}
                </span>
              ))}
            </span>
          </li>
        ))}
      </ul>
      {aRows.length > nMore && (
        <Button sKind="plain" className="justify-self-center" onClick={() => setMore(nMore + 200)}>
          {t('showMore', { n: aRows.length - nMore })}
        </Button>
      )}
      {vCheck.Added.length > 0 && (
        <details className="row-history" open={aNear.length > 0}>
          <summary>{t('masterNew', { n: vCheck.Added.length })}</summary>
          <div className="grid gap-1 px-4 pb-3">
            {aNear.map((v) => (
              <span key={`${v.Label}${v.Value}`} className="text-(--c-orange-ink)">
                {v.Label}: {t('masterNear', { value: v.Value, near: v.Near })}
              </span>
            ))}
            <span className="text-muted">{vCheck.Added.filter((v) => !v.Near).map((v) => `${v.Label}: ${v.Value}`).join(' · ')}</span>
          </div>
        </details>
      )}
    </>
  )
}

// Diperbaiki langsung di sini tanpa mengubah Excel: arti setiap status / nilai, dan isi untuk field wajib yang kosong
function Fixes({ aValues, aMissing, vPairs, vDefaults, bBusy, getOptions, onApply }) {
  const { t } = usePrefs()
  const [vPick, setPick] = useState({}) // { 'field|nilai Excel': nilai website }
  const [vFill, setFill] = useState({}) // { field: isi }
  const keyOf = (v) => `${v.Key}|${v.Value}`
  const bChanged = Object.keys(vPick).length > 0 || Object.values(vFill).some((s) => s.trim())
  if (!aValues.length && !aMissing.length) return null

  function apply() {
    const vNew = structuredClone(vPairs)
    for (const v of aValues) if (keyOf(v) in vPick) (vNew[v.Key] ??= {})[v.Value] = vPick[keyOf(v)]
    onApply(vNew, { ...vDefaults, ...vFill })
  }

  return (
    <section className="pairs">
      {aMissing.length > 0 && <b>{t('fillTitle')}</b>}
      {aMissing.map(({ Key, Count, vField: f }) => (
        <div key={Key} className="pair">
          <span>
            <b>{f.sLabel}</b> <span className="text-muted">({t('emptyCount', { n: Count })})</span>
          </span>
          <FieldInput vField={{ ...f, sType: ['steps', 'text'].includes(f.sType) ? 'line' : f.sType, sNeed: 'O', bAuto: false }} sValue={vFill[Key] ?? ''} onChange={(s) => setFill({ ...vFill, [Key]: s })} aOptions={f.sType === 'combo' || f.sType === 'multi' ? getOptions(f, vDefaults) : []} disabled={bBusy} />
        </div>
      ))}
      {aValues.length > 0 && (
        <>
          <b>{t('pairTitle')}</b>
          <p className="text-muted">{t('pairHint')}</p>
        </>
      )}
      {aValues.map((v) => (
        <label key={keyOf(v)} className="pair">
          <span className="min-w-0 break-words">
            {v.Label}: <b>{v.Value}</b> <span className="text-muted">({t('rowCount', { n: v.Count })})</span>
          </span>
          <select className="field-input" value={vPick[keyOf(v)] ?? v.To ?? '?'} disabled={bBusy} onChange={(e) => setPick({ ...vPick, [keyOf(v)]: e.target.value })}>
            {v.To === null && !(keyOf(v) in vPick) && <option value="?">{t('pairChoose')}</option>}
            {v.Choices.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
            {!v.Required && <option value="">{t('pairEmpty')}</option>}
          </select>
        </label>
      ))}
      <Button bSmall className="justify-self-start" bBusy={bBusy} disabled={!bChanged} onClick={apply}>
        {t('pairApply')}
      </Button>
    </section>
  )
}
