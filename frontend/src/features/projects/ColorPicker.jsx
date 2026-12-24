// Pilihan warna cepat, penggeser merah, hijau, biru, dan isian angka RGB atau kode HEX
import { useState } from 'react'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { aPRESETS, toHex, toRgb } from './color.js'

const aPARTS = [['red', '#e5383b'], ['green', '#3a9d4a'], ['blue', '#1f86e0']]

const readPart = (s) => (/^\d{1,3}$/.test(s) && Number(s) <= 255 ? Number(s) : null)
// Menerima #2563EB, 2563eb, dan bentuk pendek #26e
function readHex(s) {
  const sHex = s.trim().replace(/^#/, '').toLowerCase()
  if (/^[0-9a-f]{6}$/.test(sHex)) return `#${sHex}`
  return /^[0-9a-f]{3}$/.test(sHex) ? `#${[...sHex].map((x) => x + x).join('')}` : null
}

// Selama diketik, tulisannya dibiarkan apa adanya. Warna berubah begitu isinya sah, dan yang tidak sah dikembalikan saat ditinggalkan.
function TypeBox({ sLabel, sValue, read, onChange, ...vProps }) {
  const [sText, setText] = useState(null)
  return (
    <input
      {...vProps}
      type="text"
      className="field-input"
      aria-label={sLabel}
      aria-invalid={sText !== null && read(sText) === null}
      value={sText ?? sValue}
      onFocus={(e) => e.target.select()}
      onChange={(e) => {
        setText(e.target.value)
        const v = read(e.target.value)
        if (v !== null) onChange(v)
      }}
      onBlur={() => setText(null)}
      onKeyDown={(e) => e.key === 'Enter' && e.preventDefault()}
    />
  )
}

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
            <TypeBox sLabel={`${t(sName)} 0–255`} sValue={String(aRgb[i])} inputMode="numeric" maxLength={3} read={readPart} onChange={(n) => onChange(toHex(aRgb.map((x, k) => (k === i ? n : x))))} />
          </label>
        ))}
        <label className="color-hex">
          <span>HEX</span>
          <TypeBox sLabel="HEX" sValue={sColor.toUpperCase()} maxLength={7} read={readHex} onChange={onChange} />
        </label>
      </div>
    </div>
  )
}
