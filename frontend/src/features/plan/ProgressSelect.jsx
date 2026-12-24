// Pilihan 0% sampai 100%, kelipatan 10. Nilai lain yang sudah tersimpan tetap terlihat.
const aSTEPS = Array.from({ length: 11 }, (_, n) => n * 10)

export default function ProgressSelect({ nValue, onChange, className = '', ...vProps }) {
  const aShow = aSTEPS.includes(nValue) ? aSTEPS : [...aSTEPS, nValue].sort((a, b) => a - b)
  return (
    <select {...vProps} className={`field-input ${className}`} value={nValue} onChange={(e) => onChange(Number(e.target.value))}>
      {aShow.map((n) => (
        <option key={n} value={n}>
          {n}%
        </option>
      ))}
    </select>
  )
}
