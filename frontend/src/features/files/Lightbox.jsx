// Gambar ukuran penuh, dengan sebelumnya / berikutnya. Klik gambar untuk ukuran asli di tab baru.
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { apiUrl } from '../../shared/api.service.js'
import { formatDate } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, IconButton } from '../../shared/ui.jsx'

export default function Lightbox({ aFiles, iOpen, sPath, bBusy, bDelete, onOpen, onDelete, onClose }) {
  const { t } = usePrefs()
  const vBox = useRef(null)
  const [iAsk, setAsk] = useState(null) // gambar yang menunggu persetujuan hapus
  const v = aFiles[iOpen]
  const bAsk = iAsk === v.FileId
  const go = (n) => onOpen((iOpen + n + aFiles.length) % aFiles.length)
  const vKeys = useRef({})
  useEffect(() => {
    vKeys.current = { Escape: onClose, ArrowLeft: () => go(-1), ArrowRight: () => go(1) }
  })

  useEffect(() => {
    vBox.current.focus()
    // Ditangkap lebih dulu daripada form di belakangnya, supaya Esc hanya menutup gambar
    function key(e) {
      if (!vKeys.current[e.key]) return
      e.stopImmediatePropagation()
      e.preventDefault()
      vKeys.current[e.key]()
    }
    window.addEventListener('keydown', key, true)
    return () => window.removeEventListener('keydown', key, true)
  }, [])

  const sUrl = apiUrl(`${sPath}/files/${v.FileId}`)
  return createPortal(
    <div ref={vBox} className="lightbox" role="dialog" aria-modal="true" aria-label={v.Name} tabIndex={-1} onPointerDown={(e) => e.stopPropagation()}>
      <div className="lightbox-head">
        <span className="min-w-0 flex-1">
          <b className="block truncate">{v.Name}</b>
          <span className="text-[13px] opacity-75">
            {v.CreatedBy}, {formatDate(v.CreatedAt)} · {iOpen + 1}/{aFiles.length}
          </span>
        </span>
        {bDelete && (
          <Button bSmall sKind="danger" bBusy={bBusy} onClick={() => (bAsk ? onDelete(v) : setAsk(v.FileId))}>
            {t(bAsk ? 'picDeleteSure' : 'delete')}
          </Button>
        )}
        <IconButton sIcon="close" sLabel={t('close')} onClick={onClose} />
      </div>
      <a href={sUrl} target="_blank" rel="noopener noreferrer" title={t('picOriginal')} className="lightbox-body">
        <img key={v.FileId} src={sUrl} alt={v.Name} />
      </a>
      {aFiles.length > 1 && (
        <div className="flex justify-center gap-2 p-3">
          <Button sKind="plain" onClick={() => go(-1)}>
            {t('previous')}
          </Button>
          <Button sKind="plain" onClick={() => go(1)}>
            {t('next')}
          </Button>
        </div>
      )}
    </div>,
    document.body,
  )
}
