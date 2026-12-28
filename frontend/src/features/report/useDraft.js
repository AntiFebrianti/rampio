// =========================
// KONSEP LAPORAN: tersimpan sendiri 1,5 detik setelah berhenti mengetik, dan saat halaman ditinggalkan.
// Kalau orang lain mengubah konsep yang sama, penyimpanan berhenti dan user diminta memuat ulang.
// =========================
import { useCallback, useEffect, useRef, useState } from 'react'
import { apiPut } from '../../shared/api.service.js'
import { beforeReload } from '../../shared/langSwitch.js'

let vLast = Promise.resolve() // simpanan terakhir, ditunggu sebelum memuat konsep lagi
export const draftSaved = () => vLast

export default function useDraft(sPath, vKey, vStart, nStartVer) {
  const [vContent, setContent] = useState(vStart)
  const [sState, setState] = useState('') // '' | WAIT | SAVED | pesan error
  const vNow = useRef({ vContent, nVer: nStartVer, bDirty: false, bStop: false, nTimer: 0 })

  const flush = useCallback(() => {
    const v = vNow.current
    clearTimeout(v.nTimer)
    vLast = vLast.then(async () => {
      if (!v.bDirty || v.bStop) return
      v.bDirty = false
      try {
        v.nVer = (await apiPut(`${sPath}/draft`, { ...vKey, content: v.vContent, ver: v.nVer })).Ver
        if (!v.bDirty) setState('SAVED')
      } catch (vErr) {
        v.bDirty = true
        v.bStop = vErr.sCode === 'REP_CHANGED'
        setState(vErr.message)
      }
    })
    return vLast
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sPath])

  const change = useCallback((fnNew) => {
    const v = vNow.current
    v.vContent = fnNew(v.vContent)
    v.bDirty = true
    setContent(v.vContent)
    if (v.bStop) return
    setState('WAIT')
    clearTimeout(v.nTimer)
    v.nTimer = setTimeout(flush, 1500)
  }, [flush])

  useEffect(() => {
    const warn = (e) => vNow.current.bDirty && e.preventDefault()
    window.addEventListener('beforeunload', warn)
    const drop = beforeReload(flush) // ganti bahasa: tersimpan dulu
    return () => {
      drop()
      window.removeEventListener('beforeunload', warn)
      flush()
    }
  }, [flush])

  return { vContent, change, sState, flush, isSaved: () => !vNow.current.bDirty }
}
