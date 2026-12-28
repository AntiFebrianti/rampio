// Ringkasan akses satu user atau satu project: beberapa yang pertama. Sisanya dibuka dengan mengetuk "+n".
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useSticky } from '../../shared/sticky.js'
import { vACCESS_COLOR, vACCESS_TEXT } from './access.js'

const nSHOW = 4

export default function AccessChips({ aItems, sNone, sKey }) {
  const { t } = usePrefs()
  const [bAll, setAll] = useSticky(`chips:${sKey}`, false)
  if (!aItems.length) return <span className="text-muted">{sNone}</span>
  const nMore = aItems.length - nSHOW
  return (
    <span className="flex flex-wrap items-center gap-1.5">
      {aItems.slice(0, bAll ? undefined : nSHOW).map((v) => (
        <span key={v.iId} className={`chip chip-${vACCESS_COLOR[v.sAccess]}`} title={`${v.sName}: ${vACCESS_TEXT[v.sAccess]}`}>
          {v.sShort} · {vACCESS_TEXT[v.sAccess]}
        </span>
      ))}
      {nMore > 0 && (
        <button type="button" className="chip-more" aria-expanded={bAll} onClick={() => setAll(!bAll)}>
          {bAll ? t('showLess') : t('moreCount', { n: nMore })}
        </button>
      )}
    </span>
  )
}
