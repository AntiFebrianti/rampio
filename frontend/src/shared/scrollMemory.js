// =========================
// POSISI GULIR PER HALAMAN. Kembali ke halaman yang pernah dibuka: posisinya sama. Halaman baru mulai dari atas.
// Isi halaman dimuat belakangan, jadi ditunggu sampai tingginya cukup, dan berhenti menunggu begitu user menggulir sendiri.
// =========================
import { useLayoutEffect } from 'react'
import { useLocation, useSearchParams } from 'react-router-dom'
import { readSticky, writeSticky } from './sticky.js'

const nWAIT = 8000

export default function ScrollMemory() {
  const { pathname } = useLocation()
  const [vParams] = useSearchParams()
  const sKey = `scroll:${pathname}?${vParams.get('type') ?? ''}` // jenis report punya posisi sendiri

  useLayoutEffect(() => {
    history.scrollRestoration = 'manual'
    const nTop = readSticky(sKey, 0)
    const nEnd = Date.now() + nWAIT
    let nLast = nTop
    let bDone = !nTop
    let iTimer = 0
    window.scrollTo(0, 0)

    function restore() {
      const nRoom = document.documentElement.scrollHeight - window.innerHeight
      if (nRoom < nTop && Date.now() < nEnd) return
      window.scrollTo(0, nTop)
      stop()
    }
    function stop() {
      bDone = true
      clearInterval(iTimer)
    }
    const track = () => {
      if (bDone) nLast = window.scrollY
    }
    const save = () => writeSticky(sKey, Math.round(nLast))
    if (!bDone) iTimer = setInterval(restore, 60)
    const aMine = ['wheel', 'touchmove', 'keydown']
    aMine.forEach((s) => window.addEventListener(s, stop, { passive: true }))
    window.addEventListener('scroll', track, { passive: true })
    window.addEventListener('pagehide', save)
    return () => {
      stop()
      save()
      aMine.forEach((s) => window.removeEventListener(s, stop))
      window.removeEventListener('scroll', track)
      window.removeEventListener('pagehide', save)
    }
  }, [sKey])
  return null
}
