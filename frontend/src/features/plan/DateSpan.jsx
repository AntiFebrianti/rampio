// Tanggal mulai, lama hari kerja, dan tanggal selesai yang saling mengikuti: mengubah lama menggeser tanggal selesai, dan sebaliknya
import { useState } from 'react'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Field, Notice } from '../../shared/ui.jsx'
import { isDate, spanProblem, toDay, toIso } from './workdays.js'

export default function DateSpan({ vCal, sStart, sEnd, onChange }) {
  const { t } = usePrefs()
  const sWrong = spanProblem(sStart, sEnd)
  const [sTyped, setTyped] = useState(null) // selama lama hari diketik
  const bValid = isDate(sStart) && isDate(sEnd) && sEnd >= sStart
  const nDays = bValid ? vCal.count(toDay(sStart), toDay(sEnd)) : 0

  function setStart(s) {
    // Lamanya dipertahankan
    onChange(s, isDate(s) ? toIso(vCal.finish(toDay(s), Math.max(1, nDays))) : sEnd)
  }
  function setDays(s) {
    setTyped(s)
    const n = Number(s)
    if (isDate(sStart) && Number.isInteger(n) && n >= 1 && n <= 1000) onChange(sStart, toIso(vCal.finish(toDay(sStart), n)))
  }
  return (
    <>
      <div className="plan-span">
        <Field sLabel={t('startDate')} type="date" value={sStart} onChange={(e) => setStart(e.target.value)} />
        <Field sLabel={t('workdaysCount')} inputMode="numeric" maxLength={4} value={sTyped ?? String(nDays)} onChange={(e) => setDays(e.target.value)} onBlur={() => setTyped(null)} />
        <Field sLabel={t('endDate')} type="date" min={sStart} value={sEnd} onChange={(e) => onChange(sStart, e.target.value)} />
      </div>
      {sWrong && <Notice>{t(sWrong)}</Notice>}
    </>
  )
}
