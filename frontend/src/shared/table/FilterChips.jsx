// Filter yang sedang aktif, di atas tabel
import Icon from '../Icon.jsx'
import { usePrefs } from '../PrefsContext.jsx'
import { Button } from '../ui.jsx'

export default function FilterChips({ aColumns, vTable }) {
  const { t } = usePrefs()
  const aActive = aColumns.filter((c) => vTable.vFilters[c.sKey]?.length)
  if (!aActive.length) return null
  return (
    <div className="flex flex-wrap items-center gap-2">
      {aActive.map((c) => {
        const a = vTable.vFilters[c.sKey]
        const sText = a.slice(0, 3).map((s) => (s || t('emptyValue')).slice(0, 40)).join(', ')
        return (
          <button key={c.sKey} type="button" className="filter-chip" aria-label={`${t('clear')} ${c.sLabel}`} onClick={() => vTable.setFilter(c.sKey, [])}>
            {c.sLabel}: {sText}
            {a.length > 3 && ` +${a.length - 3}`}
            <Icon sName="close" />
          </button>
        )
      })}
      <Button bSmall sKind="plain" onClick={vTable.clearFilters}>
        {t('clearAll')}
      </Button>
    </div>
  )
}
