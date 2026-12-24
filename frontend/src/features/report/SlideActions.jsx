// Tombol Present, PPT, dan PDF untuk slide apa pun. Pustakanya besar, jadi baru dimuat saat tombolnya ditekan.
import { useState } from 'react'
import { saveBlob } from '../../shared/api.service.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import Present from './Present.jsx'

export default function SlideActions({ aSlides, sName, vPictures, bReady = true }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, run } = useAction()
  const [bShow, setShow] = useState(false)
  const save = (sType) =>
    run(async () => {
      saveBlob(sType === 'pdf' ? (await import('./toPdf.js')).toPdf(aSlides, sName, vPictures) : await (await import('./toPptx.js')).toPptx(aSlides, sName, vPictures), `${sName}.${sType}`)
      toast(t('fileSaved', { name: `${sName}.${sType}` }))
    })
  return (
    <>
      <Button sKind="plain" onClick={() => setShow(true)}>
        <Icon sName="report" />
        {t('present')}
      </Button>
      {['pptx', 'pdf'].map((s) => (
        <Button key={s} sKind="plain" disabled={bBusy || !bReady} onClick={() => save(s)}>
          <Icon sName="download" />
          {s === 'pdf' ? 'PDF' : 'PPT'}
        </Button>
      ))}
      {bShow && <Present aSlides={aSlides} vPictures={vPictures} onClose={() => setShow(false)} />}
    </>
  )
}
