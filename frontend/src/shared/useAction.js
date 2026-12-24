// =========================
// PROSES KE SERVER: status sibuk + pesan error dalam satu tempat
// - run     : tindakan pengguna (simpan, hapus). Klik kedua diabaikan selama yang pertama belum selesai.
//             Yang gagal juga tampil sebagai notifikasi merah, kecuali bQuiet (halaman masuk) atau pOnError mengembalikan true.
// - runLoad : memuat data. TIDAK pernah diabaikan; hanya error dari pemuatan terakhir yang ditampilkan.
//             Dipakai di useEffect, karena React bisa menjalankan effect dua kali atau memuat ulang di tengah jalan.
// =========================
import { useCallback, useRef, useState } from 'react'
import { useToast } from './ToastContext.jsx'

export default function useAction(bQuiet = false) {
  const toast = useToast()
  const [bBusy, setBusy] = useState(false)
  const [sError, setError] = useState('')
  const bLock = useRef(false)
  const nLoad = useRef(0)

  const run = useCallback(async (pWork, pOnError) => {
    if (bLock.current) return
    bLock.current = true
    setBusy(true)
    setError('')
    try {
      await pWork()
    } catch (vErr) {
      setError(vErr.message)
      if (pOnError?.(vErr) !== true && !bQuiet) toast(vErr.message, 'error')
    } finally {
      bLock.current = false
      setBusy(false)
    }
  }, [bQuiet, toast])

  const runLoad = useCallback(async (pWork) => {
    const n = ++nLoad.current
    setError('')
    try {
      await pWork()
    } catch (vErr) {
      if (n === nLoad.current) setError(vErr.message)
    }
  }, [])

  return { bBusy, sError, setError, run, runLoad }
}
