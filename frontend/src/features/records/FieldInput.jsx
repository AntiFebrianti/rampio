// Satu isian di form, menurut jenis field-nya
import Combo from '../../shared/Combo.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import LinkPicker from './LinkPicker.jsx'

const vINPUT_TYPE = { date: 'date', url: 'url' }

export default function FieldInput({ vField: f, sValue, onChange, aOptions, bBad, disabled, iProject, sLog, sSelf, vLimits }) {
  const { t } = usePrefs()
  const vProps = { id: `f-${f.sKey}`, disabled, 'aria-invalid': bBad, maxLength: f.nMax, placeholder: f.bAuto ? t('autoFilled') : f.sType === 'url' ? 'https://' : undefined }
  const change = (e) => onChange(e.target.value)
  if (f.sType === 'choice')
    return (
      <select {...vProps} className={`field-input ${f.vColors?.[sValue] ? `value-${f.vColors[sValue]}` : ''}`} value={sValue} onChange={change}>
        {(f.sNeed !== 'M' || !sValue) && <option value="">-</option>}
        {f.aOrder.map((s) => (
          <option key={s}>{s}</option>
        ))}
      </select>
    )
  if (f.sType === 'issue' || f.sType === 'source')
    return <LinkPicker {...vProps} iProject={iProject} sPath={f.sType === 'issue' ? 'issue-options' : `logs/${sLog}/sources`} sSelf={sSelf} sValue={sValue} onChange={onChange} />
  if (f.sType === 'combo' || f.sType === 'multi') return <Combo {...vProps} bMulti={f.sType === 'multi'} sValue={sValue} onChange={onChange} aOptions={aOptions} />
  if (f.sType === 'text') return <textarea {...vProps} rows={3} className="field-input" value={sValue} onChange={change} />
  return <input {...vProps} {...vLimits} type={vINPUT_TYPE[f.sType] ?? 'text'} inputMode={f.sType === 'number' ? 'decimal' : undefined} className="field-input" value={sValue} onChange={change} />
}
