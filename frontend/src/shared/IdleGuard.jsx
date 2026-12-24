// =========================
// KELUAR OTOMATIS setelah lama tidak dipakai. Lima menit sebelumnya muncul peringatan, supaya isian form sempat disimpan.
// =========================
import { useEffect, useRef, useState } from 'react'
import { apiFetch } from './api.service.js'
import { useAuth } from './AuthContext.jsx'
import { idleFor, isActive, markActive, nIDLE, nWARN } from './idle.js'
import Modal from './Modal.jsx'
import { usePrefs } from './PrefsContext.jsx'
import { Button } from './ui.jsx'

const nPING = 4 * 60_000 // mengetik lama tanpa menyimpan: server tetap diberi tahu

export default function IdleGuard() {
  const { t } = usePrefs()
  const { expire } = useAuth()
  const [nLeft, setLeft] = useState(null) // menit tersisa saat peringatan tampil
  const nPinged = useRef(0)

  useEffect(() => {
    function check() {
      const nIdle = idleFor()
      if (nIdle >= nIDLE) return expire()
      setLeft(nIdle >= nIDLE - nWARN ? Math.ceil((nIDLE - nIdle) / 60_000) : null)
      if (isActive() && Date.now() - nPinged.current > nPING) {
        nPinged.current = Date.now()
        apiFetch('/auth/status').catch(() => {})
      }
    }
    const iTimer = setInterval(check, 15_000)
    document.addEventListener('visibilitychange', check) // laptop baru dibuka lagi
    return () => {
      clearInterval(iTimer)
      document.removeEventListener('visibilitychange', check)
    }
  }, [expire])

  function stay() {
    markActive()
    setLeft(null)
    apiFetch('/auth/status').catch(() => {})
  }

  if (nLeft === null) return null
  return (
    <Modal sTitle={t('idleTitle')} onClose={stay} vFoot={<Button onClick={stay}>{t('idleStay')}</Button>}>
      <p>{t('idleSoon', { n: nLeft })}</p>
    </Modal>
  )
}
