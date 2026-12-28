// =========================
// PENCARIAN, FILTER, URUTAN, DAN HALAMAN untuk semua tabel data.
// aColumns = [{ sKey, sLabel, get(baris) -> teks, aOrder?, list? }]. aOrder dipakai untuk nilai yang punya urutan sendiri (Critical, High, ...).
// list(baris) -> beberapa nilai, untuk kolom yang isinya lebih dari satu (misalnya akses ke beberapa project).
// =========================
import { useDeferredValue, useMemo, useState } from 'react'
import { useSticky } from '../sticky.js'
import { readLocal, writeLocal } from '../storage.js'

const vCollator = new Intl.Collator('id', { numeric: true, sensitivity: 'base' }) // satu untuk semua: jauh lebih cepat daripada localeCompare
const reNUMBER = /^\d+(\.\d+)?$/
// Angka dibandingkan sebagai angka, supaya 0.25 ada sebelum 0.5. ID dan teks lain memakai urutan abjad yang mengenal nomor.
const compare = (a, b) => (reNUMBER.test(a) && reNUMBER.test(b) ? Number(a) - Number(b) : vCollator.compare(a, b))

const valuesOf = (pColumn, pRow) => pColumn.list?.(pRow) ?? [pColumn.get(pRow)]

// Jumlah baris per halaman: 10 dulu, lalu pilihan terakhir di perangkat ini. Sama untuk semua tabel.
export const aSIZES = [10, 25, 50, 100]
export function usePageSize() {
  const nSaved = Number(readLocal('DFM_ROWS'))
  const [nSize, setSize] = useState(aSIZES.includes(nSaved) ? nSaved : aSIZES[0])
  return [nSize, (n) => { setSize(n); writeLocal('DFM_ROWS', String(n)) }]
}

// Huruf besar/kecil dan spasi ganda dianggap sama: BUTTON = Button = bUTton
export const keyOf = (s) => s.trim().replace(/\s+/g, ' ').toLowerCase()

// Pilihan filter: tulisan yang berbeda besar kecilnya digabung, dan ditampilkan memakai tulisan yang paling sering dipakai
export function groupValues(aTexts) {
  const vGroups = new Map() // kunci -> { nTotal, vSpell }
  for (const s of aTexts) {
    const v = vGroups.get(keyOf(s)) ?? { nTotal: 0, vSpell: new Map() }
    v.nTotal += 1
    v.vSpell.set(s.trim(), (v.vSpell.get(s.trim()) ?? 0) + 1)
    vGroups.set(keyOf(s), v)
  }
  return [...vGroups.values()].map((v) => [[...v.vSpell].reduce((a, b) => (b[1] > a[1] ? b : a))[0], v.nTotal])
}

export function compareValues(pColumn, a, b) {
  if (!a || !b) return Number(!a) - Number(!b) // kosong selalu di bawah
  return pColumn.aOrder ? pColumn.aOrder.indexOf(a) - pColumn.aOrder.indexOf(b) : compare(a, b)
}

// sName membedakan dua tabel di halaman yang sama
export default function useTable(aRows, aColumns, sName = 'table') {
  const [sQuery, setQueryText] = useSticky(`${sName}:q`, '')
  const [vFilters, setFilters] = useSticky(`${sName}:filter`, {}) // { kolom: [nilai] }
  const [vSort, setSort] = useSticky(`${sName}:sort`, null) // { sKey, nDir }
  const [nPage, setPage] = useSticky(`${sName}:page`, 0)
  const [nSize, setSizeValue] = usePageSize()
  const [nMore, setMore] = useSticky(`${sName}:more`, 0)

  // Pencarian ditunda sedikit supaya mengetik tetap lancar, dan teks tiap baris hanya disusun sekali
  const sLater = useDeferredValue(sQuery)
  const bFind = Boolean(sLater.trim())
  const vTexts = useMemo(() => (bFind ? new Map(aRows.map((v) => [v, aColumns.map((c) => c.get(v)).join('\n').toLowerCase()])) : null), [bFind, aRows, aColumns])
  // pSkip: untuk menghitung pilihan filter, kolom itu sendiri tidak ikut disaring
  const matches = useMemo(() => {
    const sFind = sLater.trim().toLowerCase()
    const aActive = aColumns.filter((c) => vFilters[c.sKey]?.length)
    const vPicked = Object.fromEntries(aActive.map((c) => [c.sKey, new Set(vFilters[c.sKey].map(keyOf))]))
    return (pRow, pSkip) =>
      aActive.every((c) => c.sKey === pSkip || valuesOf(c, pRow).some((s) => vPicked[c.sKey].has(keyOf(s)))) &&
      (!sFind || vTexts.get(pRow).includes(sFind))
  }, [aColumns, vFilters, sLater, vTexts])

  const aFound = useMemo(() => {
    const a = aRows.filter((v) => matches(v))
    const vColumn = vSort && aColumns.find((c) => c.sKey === vSort.sKey)
    if (!vColumn) return a
    return a.sort((x, y) => {
      const sX = vColumn.get(x)
      const sY = vColumn.get(y)
      return compareValues(vColumn, sX, sY) * (sX && sY ? vSort.nDir : 1)
    })
  }, [aRows, aColumns, matches, vSort])

  const nPages = Math.max(1, Math.ceil(aFound.length / nSize))
  const iPage = Math.min(nPage, nPages - 1)
  const iFrom = iPage * nSize
  const iTo = Math.min(aFound.length, iFrom + nSize + nMore)

  function goTo(pPage) {
    setPage(pPage)
    setMore(0)
  }

  return {
    sQuery, vFilters, vSort, nSize, nMore, nPages, iPage, iFrom, iTo,
    aFound,
    nFound: aFound.length,
    aShown: aFound.slice(iFrom, iTo),
    goTo,
    setMore,
    setQuery: (s) => { setQueryText(s); goTo(0) },
    setSize: (n) => { setSizeValue(n); goTo(0) },
    setFilter: (sKey, aValues) => { setFilters({ ...vFilters, [sKey]: aValues }); goTo(0) },
    clearFilters: () => { setFilters({}); goTo(0) },
    // Klik pertama naik, kedua turun, ketiga kembali ke urutan awal
    toggleSort: (sKey) => setSort(vSort?.sKey !== sKey ? { sKey, nDir: 1 } : vSort.nDir === 1 ? { sKey, nDir: -1 } : null),
    setSort: (sKey, nDir) => setSort({ sKey, nDir }),
    // Pilihan filter satu kolom beserta jumlah barisnya
    choices: (sKey) => {
      const vColumn = aColumns.find((c) => c.sKey === sKey)
      const aFoundValues = groupValues(aRows.filter((v) => matches(v, sKey)).flatMap((v) => valuesOf(vColumn, v)))
      const vHave = new Set(aFoundValues.map(([s]) => keyOf(s)))
      const aGone = (vFilters[sKey] ?? []).filter((s) => !vHave.has(keyOf(s))).map((s) => [s, 0]) // yang tercentang tetap terlihat
      return [...aFoundValues, ...aGone].sort(([a], [b]) => compareValues(vColumn, a, b))
    },
  }
}
