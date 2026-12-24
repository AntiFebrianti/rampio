// =========================
// FILTER SATU KOLOM. Di laptop muncul di bawah ikonnya; di HP dari bawah layar, lengkap dengan pilihan kolom dan urutan.
// =========================
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { usePrefs } from '../PrefsContext.jsx'
import { Button, IconButton } from '../ui.jsx'
import { keyOf } from './useTable.js'

const nMAX = 200

export default function FilterPopup({ sKey, vRect, aColumns, vTable, onColumn, onClose, renderValue = (_, s) => s }) {
  const { t } = usePrefs()
  const vBox = useRef(null)
  const [sFind, setFind] = useState('')
  const vColumn = aColumns.find((c) => c.sKey === sKey)
  const aPicked = vTable.vFilters[sKey] ?? []
  const nDir = vTable.vSort?.sKey === sKey ? vTable.vSort.nDir : 0
  const aChoices = vTable.choices(sKey).filter(([s]) => s.toLowerCase().includes(sFind.trim().toLowerCase()))

  // Tabel yang datanya di server mengambil pilihannya saat filter dibuka
  const { load } = vTable
  useEffect(() => {
    if (!vColumn.bNoFilter) load?.(sKey)
  }, [load, sKey, vColumn.bNoFilter])

  useEffect(() => {
    const key = (e) => e.key === 'Escape' && onClose()
    const outside = (e) => !vBox.current?.contains(e.target) && onClose()
    window.addEventListener('keydown', key)
    document.addEventListener('pointerdown', outside)
    return () => {
      window.removeEventListener('keydown', key)
      document.removeEventListener('pointerdown', outside)
    }
  }, [onClose])

  const isPicked = (s) => aPicked.some((x) => keyOf(x) === keyOf(s))
  const toggle = (s) => vTable.setFilter(sKey, isPicked(s) ? aPicked.filter((x) => keyOf(x) !== keyOf(s)) : [...aPicked, s])
  const vPlace = vRect && {
    left: Math.max(8, Math.min(vRect.left - 120, window.innerWidth - 288)),
    top: Math.max(8, Math.min(vRect.bottom + 6, window.innerHeight - 380)),
  }

  return createPortal(
    <div ref={vBox} role="dialog" aria-label={`Filter ${vColumn.sLabel}`} className={`filter ${vRect ? '' : 'is-sheet'}`} style={vPlace}>
      <div className="flex items-center gap-2">
        {vRect ? (
          <b className="flex-1">{vColumn.sLabel}</b>
        ) : (
          <select className="field-input flex-1 font-semibold" aria-label={t('chooseColumn')} value={sKey} onChange={(e) => onColumn(e.target.value)}>
            {aColumns.map((c) => (
              <option key={c.sKey} value={c.sKey}>
                {c.sLabel}
              </option>
            ))}
          </select>
        )}
        {aPicked.length > 0 && (
          <Button bSmall sKind="plain" onClick={() => vTable.setFilter(sKey, [])}>
            {t('clear')}
          </Button>
        )}
        <IconButton sIcon="close" sLabel={t('close')} onClick={onClose} />
      </div>
      {!vRect && (
        <div className="segmented" role="group" aria-label={t('sort')}>
          <button type="button" aria-pressed={nDir > 0} onClick={() => vTable.setSort(sKey, 1)}>
            {t('ascending')}
          </button>
          <button type="button" aria-pressed={nDir < 0} onClick={() => vTable.setSort(sKey, -1)}>
            {t('descending')}
          </button>
        </div>
      )}
      {!vColumn.bNoFilter && (
        <>
          <input type="search" className="field-input" placeholder={t('findValue')} aria-label={t('findValue')} value={sFind} onChange={(e) => setFind(e.target.value)} />
          <div className="filter-list">
            {aChoices.slice(0, nMAX).map(([s, n]) => (
              <label key={s} className="check">
                <input type="checkbox" checked={isPicked(s)} onChange={() => toggle(s)} />
                <span className="min-w-0 flex-1 break-words">{s ? renderValue(sKey, s.length > 90 ? `${s.slice(0, 90)}...` : s) : t('emptyValue')}</span>
                <span className="text-muted">{n}</span>
              </label>
            ))}
            {!aChoices.length && <p className="p-2 text-muted">{t('noValue')}</p>}
          </div>
        </>
      )}
    </div>,
    document.body,
  )
}
