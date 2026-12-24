// Fokus dan zoom sebelum gambar diunggah: geser gambarnya, atau pakai roda mouse dan slider. Bisa juga dengan panah di keyboard.
import { useEffect, useRef, useState } from 'react'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { draw, finish, firstLight, keepInside, moveBy, nMAX_ZOOM, vFRAME } from './crop.js'

const vSTART = { nZoom: 1, x: 0.5, y: 0.5 }
const vKEYS = { ArrowLeft: [24, 0], ArrowRight: [-24, 0], ArrowUp: [0, 24], ArrowDown: [0, -24] }

export default function CropDialog({ sTitle, vPic, bPhoto, bPage, onSave, onClose }) {
  const { t } = usePrefs()
  const { bBusy, sError, run } = useAction()
  const vCanvas = useRef(null)
  const vDrag = useRef(null)
  const aFrame = vFRAME[bPhoto ? 'PHOTO' : 'LOGO']
  const [v, setV] = useState(vSTART)
  const [nLight, setLight] = useState(() => (bPage ? firstLight(vPic) : 0))
  useEffect(() => draw(vCanvas.current, vPic, aFrame, bPhoto, v, nLight), [vPic, aFrame, bPhoto, v, nLight])

  const zoom = (fnNew) => setV((x) => keepInside(vPic, aFrame, bPhoto, { ...x, nZoom: Math.min(nMAX_ZOOM, Math.max(1, fnNew(x.nZoom))) }))
  const move = (dx, dy) => setV((x) => moveBy(vPic, aFrame, bPhoto, x, dx, dy))

  // Roda mouse memperbesar gambar, bukan menggulung dialognya
  useEffect(() => {
    const vBox = vCanvas.current
    const wheel = (e) => {
      e.preventDefault()
      setV((x) => keepInside(vPic, aFrame, bPhoto, { ...x, nZoom: Math.min(nMAX_ZOOM, Math.max(1, x.nZoom * Math.exp(-e.deltaY / 500))) }))
    }
    vBox.addEventListener('wheel', wheel, { passive: false })
    return () => vBox.removeEventListener('wheel', wheel)
  }, [vPic, aFrame, bPhoto])

  function drag(e) {
    if (!vDrag.current) return
    const n = aFrame[0] / vCanvas.current.clientWidth
    move((e.clientX - vDrag.current[0]) * n, (e.clientY - vDrag.current[1]) * n)
    vDrag.current = [e.clientX, e.clientY]
  }

  const save = () =>
    run(async () => {
      await onSave(await finish(vCanvas.current, bPhoto))
      onClose()
    })

  return (
    <Modal
      bWide
      sTitle={sTitle}
      onClose={onClose}
      onSubmit={save}
      vFoot={
        <>
          <Button sKind="plain" className="mr-auto" onClick={() => setV(vSTART)}>
            {t('cropReset')}
          </Button>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy}>
            {t('cropUse')}
          </Button>
        </>
      }
    >
      <p className="field-hint">{t(bPhoto ? 'cropHint' : 'cropHintLogo')}</p>
      <canvas
        ref={vCanvas}
        className={`crop-frame ${bPhoto ? 'is-photo' : ''}`}
        tabIndex={0}
        role="img"
        aria-label={t('cropHint')}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId)
          vDrag.current = [e.clientX, e.clientY]
        }}
        onPointerMove={drag}
        onPointerUp={() => (vDrag.current = null)}
        onPointerCancel={() => (vDrag.current = null)}
        onKeyDown={(e) => {
          if (!vKEYS[e.key]) return
          e.preventDefault()
          move(...vKEYS[e.key])
        }}
      />
      <div className="crop-line">
        <label htmlFor="crop-zoom">Zoom</label>
        <Button bSmall sKind="plain" aria-label={t('zoomOut')} title={t('zoomOut')} disabled={v.nZoom <= 1} onClick={() => zoom((n) => n / 1.2)}>
          &minus;
        </Button>
        <input id="crop-zoom" type="range" min={1} max={nMAX_ZOOM} step={0.01} value={v.nZoom} onChange={(e) => zoom(() => Number(e.target.value))} />
        <Button bSmall sKind="plain" aria-label={t('zoomIn')} title={t('zoomIn')} disabled={v.nZoom >= nMAX_ZOOM} onClick={() => zoom((n) => n * 1.2)}>
          +
        </Button>
        <span className="w-12 text-right text-muted">{Math.round(v.nZoom * 100)}%</span>
      </div>
      {bPage && (
        <div className="crop-line">
          <label htmlFor="crop-light">{t('cropLight')}</label>
          <input id="crop-light" type="range" min={0} max={95} step={5} value={nLight} onChange={(e) => setLight(Number(e.target.value))} />
          <span className="w-12 text-right text-muted">{nLight}%</span>
        </div>
      )}
      {bPage && nLight < 80 && firstLight(vPic) > 0 && <p className="field-hint">{t('cropLightHint')}</p>}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
