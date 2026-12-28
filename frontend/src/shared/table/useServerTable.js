// =========================
// SAMA DENGAN useTable, tetapi mencari, menyaring, dan mengurutkan dikerjakan server. Untuk data yang bisa sangat panjang (riwayat).
// sExtra = parameter tambahan yang sudah berbentuk teks, misalnya rentang tanggal
// =========================
import { useCallback, useEffect, useState } from 'react'
import { apiFetch } from '../api.service.js'
import { useSticky } from '../sticky.js'
import useAction from '../useAction.js'
import { keyOf, usePageSize } from './useTable.js'

const nMAX = 500 // batas server untuk satu pengambilan

export default function useServerTable(sPath, sExtra = '', sName = 'table') {
  const { sError, runLoad } = useAction()
  const [sQuery, setQueryText] = useSticky(`${sName}:q`, '')
  const [sLater, setLater] = useState(sQuery.trim()) // baru dikirim setelah berhenti mengetik sebentar
  const [vFilters, setFilters] = useSticky(`${sName}:filter`, {})
  const [vSort, setSort] = useSticky(`${sName}:sort`, null)
  const [nPage, setPage] = useSticky(`${sName}:page`, 0)
  const [nSize, setSizeValue] = usePageSize()
  const [nMore, setMore] = useSticky(`${sName}:more`, 0)
  const [vData, setData] = useState(null)
  const [nTurn, setTurn] = useState(0)
  const [vChoices, setChoices] = useState({})
  const [sOldExtra, setOldExtra] = useState(sExtra)

  function goTo(pPage) {
    setPage(pPage)
    setMore(0)
  }

  if (sOldExtra !== sExtra) {
    setOldExtra(sExtra)
    goTo(0)
  }

  useEffect(() => {
    const iTimer = setTimeout(() => setLater(sQuery.trim()), 300)
    return () => clearTimeout(iTimer)
  }, [sQuery])

  const vParams = new URLSearchParams(sExtra)
  if (sLater) vParams.set('q', sLater)
  for (const [sKey, a] of Object.entries(vFilters)) for (const s of a) vParams.append(sKey, s)
  const sFind = vParams.toString()
  const iFrom = nPage * nSize
  const sPage = `sort=${vSort?.sKey ?? 'Time'}&desc=${vSort ? vSort.nDir < 0 : true}&offset=${iFrom}&limit=${Math.min(nMAX, nSize + nMore)}`

  useEffect(() => {
    let bOld = false // balasan lama yang datang terlambat diabaikan
    runLoad(async () => {
      const vNew = await apiFetch(`${sPath}?${sFind}&${sPage}`)
      if (bOld) return
      if (!vNew.Rows.length && vNew.Total) goTo(0) // halaman yang diingat sudah tidak ada
      setData(vNew)
    })
    return () => {
      bOld = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sPath, sFind, sPage, nTurn, runLoad])

  const load = useCallback((sKey) => apiFetch(`${sPath}/choices?column=${sKey}&${sFind}`).then((a) => setChoices((v) => ({ ...v, [sKey]: a })), () => {}), [sPath, sFind])

  const nFound = vData?.Total ?? 0
  return {
    bReady: Boolean(vData), sError, sQuery, vFilters, vSort, nSize, nMore, iFrom, load, goTo, setMore, nFound,
    reload: () => { setTurn((n) => n + 1); goTo(0) },
    iPage: nPage,
    nPages: Math.max(1, Math.ceil(nFound / nSize)),
    iTo: iFrom + (vData?.Rows.length ?? 0),
    aShown: vData?.Rows ?? [],
    setQuery: (s) => { setQueryText(s); goTo(0) },
    setSize: (n) => { setSizeValue(n); goTo(0) },
    setFilter: (sKey, aValues) => { setFilters({ ...vFilters, [sKey]: aValues }); goTo(0) },
    clearFilters: () => { setFilters({}); goTo(0) },
    toggleSort: (sKey) => { setSort(vSort?.sKey !== sKey ? { sKey, nDir: 1 } : vSort.nDir === 1 ? { sKey, nDir: -1 } : null); goTo(0) },
    setSort: (sKey, nDir) => { setSort({ sKey, nDir }); goTo(0) },
    choices: (sKey) => {
      const a = vChoices[sKey] ?? []
      return [...a, ...(vFilters[sKey] ?? []).filter((s) => !a.some(([x]) => keyOf(x) === keyOf(s))).map((s) => [s, 0])]
    },
  }
}
