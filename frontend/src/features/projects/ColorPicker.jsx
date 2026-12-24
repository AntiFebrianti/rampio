// Pilihan warna cepat + penggeser merah, hijau, biru
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { aPRESETS, toHex, toRgb } from './color.js'

const aPARTS = [['red', '#e5383b'], ['green', '#3a9d4a'], ['blue', '#1f86e0']]

export default function ColorPicker({ sColor, onChange }) {
  const { t } = usePrefs()
  const aRgb = toRgb(sColor)
  return (
    <div className="grid gap-4">
      <div className="color-dots" role="group" aria-label={t('color')}>
        {aPRESETS.map((s) => (
          <button key={s} type="button" style={{ background: s }} aria-label={s} aria-pressed={s === sColor} onClick={() => onChange(s)} />
        ))}
      </div>
      <div className="grid gap-2.5">
        {aPARTS.map(([sName, sInk], i) => (
          <label key={sName} className="color-slide">
            {t(sName)}
            <input type="range" min="0" max="255" value={aRgb[i]} style={{ '--c': sInk }} onChange={(e) => onChange(toHex(aRgb.map((n, x) => (x === i ? Number(e.target.value) : n))))} />
            <span>{aRgb[i]}</span>
          </label>
        ))}
      </div>
    </div>
  )
}
