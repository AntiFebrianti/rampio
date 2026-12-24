// =========================
// EDIT LANGSUNG DI TABEL. Enter / klik di luar = simpan, Esc = batal. Di isian panjang, Enter membuat baris baru.
// Bila gagal (misalnya bentrok dengan orang lain), teks tetap ada: Enter = ganti dengan sadar, Esc = batal.
// =========================
import { useRef, useState } from 'react'
import Combo from '../../shared/Combo.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'

export default function EditCell({ vField, sValue, aOptions, vLimits, onSave, onCancel }) {
  const { t } = usePrefs()
  const [sText, setText] = useState(sValue)
  const [sError, setError] = useState('')
  const bDone = useRef(false)

  async function finish(pText) {
    if (bDone.current) return
    bDone.current = true
    if (pText === null || pText.trim() === sValue) onCancel()
    else {
      setText(pText)
      const sFailed = await onSave(pText.trim())
      if (!sFailed) return
      setError(sFailed)
      bDone.current = false
    }
  }

  function key(e) {
    if (e.key === 'Escape') finish(null)
    else if (e.key === 'Enter' && (vField.sType !== 'text' || e.ctrlKey || e.metaKey)) {
      e.preventDefault()
      finish(sText)
    }
  }

  const vProps = { autoFocus: true, 'aria-label': vField.sLabel, maxLength: vField.nMax, onBlur: () => !sError && finish(sText), onKeyDown: key }
  let vInput
  if (vField.sType === 'choice')
    vInput = (
      <select className="field-input" autoFocus aria-label={vField.sLabel} value={sText} onChange={(e) => finish(e.target.value)} onBlur={() => !sError && finish(null)} onKeyDown={key}>
        {vField.sNeed !== 'M' && <option value="">-</option>}
        {vField.aOrder.map((s) => (
          <option key={s}>{s}</option>
        ))}
      </select>
    )
  else if (vField.sType === 'combo' || vField.sType === 'multi')
    vInput = <Combo {...vProps} bMulti={vField.sType === 'multi'} sValue={sText} onChange={setText} onBlur={(s) => !sError && finish(s)} aOptions={aOptions} />
  else if (vField.sType === 'text') vInput = <textarea {...vProps} rows={4} className="field-input" value={sText} onChange={(e) => setText(e.target.value)} />
  else vInput = <input {...vProps} {...vLimits} type={vField.sType === 'date' ? 'date' : 'text'} className="field-input" value={sText} onChange={(e) => setText(e.target.value)} />

  return (
    <>
      {vInput}
      {sError && (
        <p role="alert" className="cell-error">
          {sError} {t('cellRetry')}
        </p>
      )}
    </>
  )
}
