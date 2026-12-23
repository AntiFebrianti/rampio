// =========================
// PROSES KE SERVER: status sibuk + pesan error dalam satu tempat
// - run     : tindakan pengguna (simpan, hapus). Klik kedua diabaikan selama yang pertama belum selesai.
// - runLoad : memuat data. TIDAK pernah diabaikan; hanya error dari pemuatan terakhir yang ditampilkan.
//             Dipakai di useEffect, karena React bisa menjalankan effect dua kali atau memuat ulang di tengah jalan.
// =========================
import { useCallback, useRef, useState } from 'react'

export default function useAction() {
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
      pOnError?.(vErr)
    } finally {
      bLock.current = false
      setBusy(false)
    }
  }, [])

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
