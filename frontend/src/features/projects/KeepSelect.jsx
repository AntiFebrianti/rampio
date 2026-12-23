import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Select } from '../../shared/ui.jsx'
import { aKEEP } from './keep.js'

export default function KeepSelect({ nValue, onChange, disabled }) {
  const { t } = usePrefs()
  return (
    <Select sLabel={t('keep')} sHint={t('keepHint')} value={nValue} onChange={(e) => onChange(Number(e.target.value))} disabled={disabled}>
      {aKEEP.map((n) => (
        <option key={n} value={n}>
          {t('months', { n })}
        </option>
      ))}
    </Select>
  )
}
