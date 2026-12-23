// Ringkasan akses satu user atau satu project: beberapa yang pertama, sisanya sebagai jumlah
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { vACCESS_COLOR, vACCESS_TEXT } from './access.js'

const nSHOW = 4

export default function AccessChips({ aItems, sNone }) {
  const { t } = usePrefs()
  if (!aItems.length) return <span className="text-muted">{sNone}</span>
  const aMore = aItems.slice(nSHOW)
  return (
    <span className="flex flex-wrap gap-1.5">
      {aItems.slice(0, nSHOW).map((v) => (
        <span key={v.iId} className={`chip chip-${vACCESS_COLOR[v.sAccess]}`} title={`${v.sName}: ${vACCESS_TEXT[v.sAccess]}`}>
          {v.sShort} · {vACCESS_TEXT[v.sAccess]}
        </span>
      ))}
      {aMore.length > 0 && (
        <span className="chip chip-gray" title={aMore.map((v) => `${v.sName}: ${vACCESS_TEXT[v.sAccess]}`).join('\n')}>
          {t('moreCount', { n: aMore.length })}
        </span>
      )}
    </span>
  )
}
