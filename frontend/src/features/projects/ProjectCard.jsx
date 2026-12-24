// Kartu satu project: kode, nama, ID kategori, dan skenario yang lulus
import { useNavigate } from 'react-router-dom'
import { formatDate } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { percentOf } from '../logs/logStats.js'
import { colorStyle } from './color.js'

export default function ProjectCard({ v }) {
  const { t } = usePrefs()
  const navigate = useNavigate()
  const { Passed: nPassed, Total: nTotal } = v.Tests ?? { Passed: 0, Total: 0 }
  const nPercent = nTotal ? percentOf(nPassed, nTotal) : 0
  return (
    <button type="button" className="project-card" style={colorStyle(v.Color)} onClick={() => navigate(`/p/${v.Code}`)}>
      <span className="flex items-start gap-2.5">
        <span className="project-code">{v.Code}</span>
        <span className="project-card-name">{v.Name}</span>
      </span>
      <span className="text-muted">{v.CategoryId || t('catNoId')}</span>
      <span className="mt-1.5 flex justify-between gap-2 text-[13px]">
        {nTotal ? (
          <>
            <b>{t('catPassed', { n: nPercent })}</b>
            <span className="text-muted">{t('catOf', { a: nPassed, b: nTotal })}</span>
          </>
        ) : (
          <span className="text-muted">{t('catNoTests')}</span>
        )}
      </span>
      <span className="project-bar">
        <i style={{ width: `${nPercent}%` }} />
      </span>
      <span className="text-[13px] text-muted">{t('lastUsed', { date: formatDate(v.LastUsed) })}</span>
    </button>
  )
}
