// =========================
// JENDELA DIALOG. Tutup: X, ketuk latar, atau Esc. onSubmit diisi -> isi dialog menjadi form.
// aNeed = [[belum benar?, nama isian]]: ditulis di samping tombol, supaya jelas kenapa tombolnya belum bisa ditekan.
// =========================
import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { usePrefs } from './PrefsContext.jsx'
import { IconButton } from './ui.jsx'

export default function Modal({ sTitle, bWide, onClose, onSubmit, vFoot, aNeed = [], children }) {
  const { t } = usePrefs()
  const sNeed = aNeed.filter(([b]) => b).map(([, s]) => s).join(', ')
  const vBack = useRef(null)
  const fnClose = useRef(onClose)
  useEffect(() => {
    fnClose.current = onClose
  })

  useEffect(() => {
    const vFocus = document.activeElement
    const key = (e) => e.key === 'Escape' && fnClose.current()
    window.addEventListener('keydown', key)
    document.body.style.overflow = 'hidden'
    vBack.current.querySelector('.modal-body :is(input, select, textarea):not(:disabled), .modal-foot button')?.focus()
    return () => {
      window.removeEventListener('keydown', key)
      document.body.style.overflow = ''
      vFocus?.focus?.()
    }
  }, [])

  function submit(e) {
    e.preventDefault()
    onSubmit?.()
  }

  return createPortal(
    <div ref={vBack} className="modal" onPointerDown={(e) => e.target === e.currentTarget && onClose()}>
      <form role="dialog" aria-modal="true" aria-label={sTitle} className={`modal-box ${bWide ? 'is-wide' : ''}`} onSubmit={submit} noValidate>
        <div className="modal-head">
          <h2 className="modal-title">{sTitle}</h2>
          <IconButton sIcon="close" sLabel={t('close')} onClick={onClose} />
        </div>
        <div className="modal-body">{children}</div>
        <div className="modal-foot">
          {sNeed && <p className="modal-need" role="status">{t('needFill', { fields: sNeed })}</p>}
          {vFoot}
        </div>
      </form>
    </div>,
    document.body,
  )
}
