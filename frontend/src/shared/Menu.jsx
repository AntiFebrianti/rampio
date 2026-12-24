// Tombol dengan menu kecil di bawahnya. sAvatar = tombolnya inisial nama, dan vHead = isi di atas menunya. aItems = [{ sIcon, sText, onClick }]. Tertutup dengan memilih, klik di luar, atau Esc.
import { useCallback, useRef, useState } from 'react'
import Icon from './Icon.jsx'
import { Button } from './ui.jsx'
import useOutside from './useOutside.js'

export default function Menu({ sIcon, sLabel, sAvatar, vHead, aItems, bBusy }) {
  const vBox = useRef(null)
  const [bOpen, setOpen] = useState(false)

  const close = useCallback(() => setOpen(false), [])
  useOutside(vBox, bOpen, close)

  return (
    <div ref={vBox} className="relative">
      {sAvatar ? (
        <button type="button" className="avatar-button" aria-label={sLabel} title={sLabel} aria-haspopup="menu" aria-expanded={bOpen} onClick={() => setOpen((b) => !b)}>
          <span className="avatar">{sAvatar}</span>
        </button>
      ) : (
        <Button sKind="plain" bBusy={bBusy} aria-haspopup="menu" aria-expanded={bOpen} onClick={() => setOpen((b) => !b)}>
          <Icon sName={sIcon} />
          {sLabel}
          <Icon sName="down" />
        </Button>
      )}
      {bOpen && (
        <div role="menu" className={`menu ${sAvatar ? 'is-right' : ''}`}>
          {vHead && <div className="menu-head">{vHead}</div>}
          {aItems.map((v) => (
            <button
              key={v.sText}
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false)
                v.onClick()
              }}
            >
              <Icon sName={v.sIcon} />
              {v.sText}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
