// =========================
// TABEL SERAGAM: cari, filter, urutan, tampilkan lebih banyak / sedikit, jumlah baris, dan halaman. Di HP setiap baris menjadi kartu.
// vTable  = hasil useTable (data di browser) atau useServerTable (data di server)
// aColumns = kolom useTable + { render?(baris), bPlain?, bNoFilter?, bHidden? (hanya ikut dicari), sClass? }
// children = tombol atau isian tambahan di sebelah kotak cari
// Tabel log (RecordTable.jsx) memakai alat yang sama, ditambah edit di sel dan kolom beku.
// =========================
import { useCallback, useState } from 'react'
import Icon from '../Icon.jsx'
import { usePrefs } from '../PrefsContext.jsx'
import { Button } from '../ui.jsx'
import useMobile from '../useMobile.js'
import FilterChips from './FilterChips.jsx'
import FilterPopup from './FilterPopup.jsx'
import HeadCell from './HeadCell.jsx'
import Pager from './Pager.jsx'

export default function DataTable({ vTable, aColumns, rowKey, rowClass, sSearch, sEmpty, children }) {
  const { t } = usePrefs()
  const bMobile = useMobile()
  const [vFilter, setFilter] = useState(null) // { sKey, vRect }
  const close = useCallback(() => setFilter(null), [])
  const aShow = aColumns.filter((c) => !c.bHidden)
  const aPick = aShow.filter((c) => !c.bPlain)
  const bFind = Boolean(vTable.sQuery.trim() || Object.values(vTable.vFilters).some((a) => a.length))

  return (
    <>
      <div className="flex flex-wrap items-center gap-2.5">
        <input type="search" className="field-input md:w-72" placeholder={sSearch ?? t('searchAll')} aria-label={sSearch ?? t('searchAll')} value={vTable.sQuery} onChange={(e) => vTable.setQuery(e.target.value)} />
        {bMobile && (
          <Button sKind="plain" onClick={() => setFilter({ sKey: aPick[0].sKey, vRect: null })}>
            <Icon sName="filter" />
            {t('filterSort')}
          </Button>
        )}
        {children}
      </div>
      <FilterChips aColumns={aPick} vTable={vTable} />
      {vTable.nFound ? (
        <>
          <div className="grid-box is-list" tabIndex={0} role="region" aria-label="Table">
            <table className="grid-table">
              <thead>
                <tr>
                  {aShow.map((c) => (
                    <HeadCell key={c.sKey} vColumn={c} vTable={vTable} onFilter={(sKey, vRect) => setFilter({ sKey, vRect })} />
                  ))}
                </tr>
              </thead>
              <tbody>
                {vTable.aShown.map((v) => (
                  <tr key={rowKey(v)} className={rowClass?.(v)}>
                    {aShow.map((c) => (
                      <td key={c.sKey} className={c.sClass}>
                        {c.render ? c.render(v) : c.get(v)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager vTable={vTable} />
        </>
      ) : (
        <div className="card empty">
          <b>{bFind || !sEmpty ? t('noMatch') : sEmpty}</b>
          {bFind && <span className="text-muted">{t('noMatchHint')}</span>}
        </div>
      )}
      {vFilter && <FilterPopup key={vFilter.sKey} {...vFilter} aColumns={aPick} vTable={vTable} onColumn={(sKey) => setFilter({ sKey, vRect: null })} onClose={close} />}
    </>
  )
}
