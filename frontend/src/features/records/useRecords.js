// =========================
// DATA SATU LOG DI SATU PROJECT + KERJA BERSAMA
// Setiap 15 detik (hanya saat tab terlihat; sekali semenit bila layarnya tidak disentuh) mengambil perubahan orang lain dan sel yang sedang mereka edit.
// =========================
import { useCallback, useEffect, useRef, useState } from 'react'
import { apiDelete, apiFetch, apiPost, apiPut } from '../../shared/api.service.js'
import { isDue } from '../../shared/idle.js'
import useAction from '../../shared/useAction.js'

const nBACK = 5_000 // jarak paling dekat antara dua pengambilan saat kursor kembali ke halaman ini
const nEVERY = 15000
// Satu per tab browser. Bukan randomUUID, karena itu tidak tersedia saat dibuka lewat alamat IP di HP
const sCLIENT = Array.from(crypto.getRandomValues(new Uint8Array(12)), (n) => n.toString(16).padStart(2, '0')).join('')
const timeOf = (pRow) => Date.parse(pRow?.UpdatedAt ?? 0)

export default function useRecords(iProject, sLog) {
  const sPath = `/projects/${iProject}/records/${sLog}`
  const [aRows, setRows] = useState(null) // null = sedang dimuat
  const [aEditing, setEditing] = useState([])
  const { sError, runLoad } = useAction()
  const vSync = useRef({ sSince: null, vCell: null, bBusy: false, bAgain: false, nAt: 0 })

  // Menggabungkan baris dari server: baru, berubah, atau terhapus
  const merge = useCallback((pRows) => {
    if (!pRows.length) return
    setRows((a) => {
      const vById = new Map((a ?? []).map((v) => [v.RowId, v]))
      for (const v of pRows) {
        if (v.Deleted) vById.delete(v.RowId)
        else if (!(timeOf(vById.get(v.RowId)) > timeOf(v))) vById.set(v.RowId, v) // balasan yang datang terlambat tidak menimpa yang lebih baru
      }
      return [...vById.values()].sort((x, y) => x.RowId - y.RowId)
    })
  }, [])

  const load = useCallback(
    () =>
      runLoad(async () => {
        const aAll = []
        let iAfter = 0
        let sNow = null
        while (iAfter !== null) {
          const vData = await apiFetch(`${sPath}?after=${iAfter}`)
          aAll.push(...vData.Rows)
          sNow ??= vData.Now
          iAfter = vData.Next
        }
        vSync.current.sSince = sNow
        setRows(aAll)
      }),
    [sPath, runLoad],
  )

  const sync = useCallback(async () => {
    const v = vSync.current
    if (!v.sSince) return
    v.bAgain = true
    if (v.bBusy) return // putaran yang sedang jalan akan mengulang sekali lagi
    v.bBusy = true
    v.nAt = Date.now()
    try {
      while (v.bAgain) {
        v.bAgain = false
        const vData = await apiPost(`${sPath}/sync`, { clientId: sCLIENT, since: v.sSince, ...v.vCell })
        if (vData.Reload) await load()
        else {
          v.sSince = vData.Now
          merge(vData.Rows)
        }
        setEditing((a) => (a.length || vData.Editing.length ? vData.Editing : a))
      }
    } catch {
      // Koneksi putus sebentar: dicoba lagi pada putaran berikutnya
    } finally {
      v.bBusy = false
      v.bAgain = false
    }
  }, [sPath, load, merge])

  useEffect(() => {
    const v = vSync.current
    load()
    const tick = () => document.visibilityState === 'visible' && sync()
    const iTimer = setInterval(() => (v.vCell || isDue(v.nAt)) && tick(), nEVERY)
    document.addEventListener('visibilitychange', tick)
    // Kembali ke jendela ini: langsung diperbarui, tidak menunggu putaran berikutnya
    const back = () => Date.now() - v.nAt > nBACK && tick()
    window.addEventListener('focus', back)
    document.documentElement.addEventListener('pointerenter', back)
    return () => {
      clearInterval(iTimer)
      document.removeEventListener('visibilitychange', tick)
      window.removeEventListener('focus', back)
      document.documentElement.removeEventListener('pointerenter', back)
      if (v.vCell) {
        v.vCell = null
        sync()
      }
    }
  }, [load, sync])

  // Memberi tahu user lain sel mana yang sedang diedit (null = selesai)
  const setCell = useCallback(
    (iRow, sField = '') => {
      vSync.current.vCell = iRow ? { rowId: iRow, field: sField } : null
      sync()
    },
    [sync],
  )

  const create = async (pValues) => {
    const vData = await apiPost(sPath, { values: pValues })
    merge([vData.Row])
    return vData
  }

  // pBase = nilai yang dilihat sebelum mengedit. Bila orang lain sudah mengubahnya, server menolak dan mengirim nilai terbaru.
  const update = async (pRow, pChanges) => {
    const vBase = Object.fromEntries(Object.keys(pChanges).map((s) => [s, pRow[s]]))
    try {
      const vData = await apiPut(`${sPath}/${pRow.RowId}`, { changes: pChanges, base: vBase })
      merge([vData.Row])
      return vData
    } catch (vErr) {
      if (vErr.aData?.Row) merge([vErr.aData.Row])
      throw vErr
    }
  }

  const remove = async (pRow) => {
    await apiDelete(`${sPath}/${pRow.RowId}`)
    merge([{ RowId: pRow.RowId, Deleted: true }])
  }

  // Jumlah gambar di satu baris, supaya tabel langsung ikut berubah
  const setFiles = (iRow, nFiles) => setRows((a) => a?.map((v) => (v.RowId === iRow ? { ...v, Files: nFiles } : v)))

  const copy = async (pFrom, pRowIds) => {
    const aNew = await apiPost(`${sPath}/copy`, { source: pFrom, rowIds: pRowIds })
    merge(aNew)
    return aNew.length
  }

  return { aRows, aEditing, sError, load, create, update, remove, copy, setFiles, setCell }
}
