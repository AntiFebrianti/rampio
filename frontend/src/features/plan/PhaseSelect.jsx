// Pilihan "Masuk ke fase" di dialog log. Tidak tampil bila project belum punya fase.
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Select } from '../../shared/ui.jsx'

export default function PhaseSelect({ iProject, iPhase, onChange }) {
  const { t } = usePrefs()
  const [aPhases, setPhases] = useState([])
  useEffect(() => {
    apiFetch(`/projects/${iProject}/plan`).then((v) => setPhases(v.Phases), () => {})
  }, [iProject])
  if (!aPhases.length) return null
  return (
    <Select sLabel={t('inPhase')} sHint={t('inPhaseHint')} value={iPhase} onChange={(e) => onChange(Number(e.target.value))}>
      <option value={0}>{t('noPhasePick')}</option>
      {aPhases.map((v) => (
        <option key={v.PhaseId} value={v.PhaseId}>
          {v.Name}
        </option>
      ))}
    </Select>
  )
}
