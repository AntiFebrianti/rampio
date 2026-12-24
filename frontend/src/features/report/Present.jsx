// Slide satu layar penuh untuk share screen. Panah atau klik untuk pindah, Esc untuk keluar.
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { IconButton } from '../../shared/ui.jsx'
import Slide from './Slide.jsx'

export default function Present({ aSlides, vPictures, onClose }) {
  const { t } = usePrefs()
  const vBox = useRef(null)
  const [i, setI] = useState(0)
  const fnClose = useRef(onClose)
  useEffect(() => {
    fnClose.current = onClose
  })

  useEffect(() => {
    let bFull = false
    // Ditolak browser (misalnya di iPhone): tetap tampil menutupi halaman
    vBox.current.requestFullscreen?.().then(() => (bFull = true), () => {})
    const key = (e) => {
      if (['ArrowRight', 'ArrowDown', 'PageDown', ' '].includes(e.key)) setI((n) => Math.min(aSlides.length - 1, n + 1))
      if (['ArrowLeft', 'ArrowUp', 'PageUp'].includes(e.key)) setI((n) => Math.max(0, n - 1))
      if (e.key === 'Escape') fnClose.current()
    }
    const left = () => bFull && !document.fullscreenElement && fnClose.current()
    window.addEventListener('keydown', key)
    document.addEventListener('fullscreenchange', left)
    return () => {
      window.removeEventListener('keydown', key)
      document.removeEventListener('fullscreenchange', left)
      if (document.fullscreenElement) document.exitFullscreen()
    }
  }, [aSlides.length])

  return createPortal(
    <div ref={vBox} className="report-present" role="dialog" aria-modal="true" aria-label={t('present')} onClick={() => setI((n) => (n + 1) % aSlides.length)}>
      <Slide aShapes={aSlides[Math.min(i, aSlides.length - 1)]} sLabel={`${i + 1} / ${aSlides.length}`} vPictures={vPictures} />
      <span className="report-exit" onClick={(e) => e.stopPropagation()}>
        <IconButton sIcon="close" sLabel={t('close')} onClick={onClose} />
      </span>
    </div>,
    document.body,
  )
}
