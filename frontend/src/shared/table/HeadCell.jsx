// Judul kolom: klik nama untuk mengurutkan, klik ikon corong untuk filter. bPlain = tulisan saja, bNoFilter = hanya urutan.
import Icon from '../Icon.jsx'

export default function HeadCell({ vColumn, vTable, onFilter, className = '' }) {
  const nDir = vTable.vSort?.sKey === vColumn.sKey ? vTable.vSort.nDir : 0
  const bFiltered = vTable.vFilters[vColumn.sKey]?.length > 0
  if (vColumn.bPlain) return <th className={`${className} is-plain`}>{vColumn.sLabel}</th>
  return (
    <th className={className} aria-sort={nDir ? (nDir > 0 ? 'ascending' : 'descending') : undefined}>
      <span className="grid-head">
        <button type="button" className={`grid-sort ${nDir > 0 ? 'is-up' : ''} ${nDir < 0 ? 'is-down' : ''}`} onClick={() => vTable.toggleSort(vColumn.sKey)}>
          {vColumn.sLabel}
          <Icon sName="sort" />
        </button>
        {!vColumn.bNoFilter && (
          <button type="button" className={`grid-filter ${bFiltered ? 'is-on' : ''}`} aria-label={`Filter ${vColumn.sLabel}`} onClick={(e) => onFilter(vColumn.sKey, e.currentTarget.getBoundingClientRect())}>
            <Icon sName="filter" />
          </button>
        )}
      </span>
    </th>
  )
}
