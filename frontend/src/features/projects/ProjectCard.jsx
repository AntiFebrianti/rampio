// Kartu satu project: kode, nama, ID kategori, dan fase hari ini
import { useNavigate } from 'react-router-dom'
import { formatDate } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { colorStyle } from './color.js'
import PhaseToday from './PhaseToday.jsx'

export default function ProjectCard({ v }) {
  const { t } = usePrefs()
  const navigate = useNavigate()
  return (
    <button type="button" className="project-card" style={colorStyle(v.Color)} onClick={() => navigate(`/p/${v.Code}`)}>
      <span className="flex items-start gap-2.5">
        <span className="project-code">{v.Code}</span>
        <span className="project-card-name">{v.Name}</span>
      </span>
      <span className="text-muted">{v.CategoryId || t('catNoId')}</span>
      <PhaseToday v={v.Phase} />
      <span className="text-[13px] text-muted">{t('lastUsed', { date: formatDate(v.LastUsed) })}</span>
    </button>
  )
}
