// =========================
// GAMBAR BUKTI DI FORM: pilih file, tarik ke kotak, atau tempel dengan Ctrl+V.
// Data yang sudah ada: gambar langsung tersimpan. Data baru: gambar menunggu sampai datanya disimpan.
// =========================
import { useEffect, useRef, useState } from 'react'
import { apiDelete, apiUrl } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { isMine } from '../guest/rules.js'
import Lightbox from './Lightbox.jsx'
import { sendPictures, useOutbox } from './outbox.js'
import { shrinkImage } from './shrink.js'

// Tanpa onRemove = sedang dikirim
function PendingPicture({ vPic, onRemove }) {
  const { t } = usePrefs()
  const vImg = useRef(null)
  useEffect(() => {
    const sUrl = URL.createObjectURL(vPic.vThumb)
    vImg.current.src = sUrl
    return () => URL.revokeObjectURL(sUrl)
  }, [vPic])
  return (
    <span className={`pic ${onRemove ? '' : 'is-sending'}`}>
      <img ref={vImg} alt={vPic.sName} />
      {onRemove && (
        <button type="button" className="pic-x" aria-label={`${t('delete')} ${vPic.sName}`} onClick={onRemove}>
          <Icon sName="close" />
        </button>
      )}
    </span>
  )
}

export default function EvidenceBox({ sGroup, sTitle, sPath, iRow, sId, aFiles, setFiles, aPending, setPending, bEdit, bManage, bActive, onActive }) {
  const { t } = usePrefs()
  const { vUser } = useAuth()
  const { bBusy, sError, setError, run } = useAction()
  const [bOver, setOver] = useState(false)
  const [iOpen, setOpen] = useState(null) // gambar yang sedang dilihat besar
  const aMine = aFiles.filter((v) => v.Group === sGroup)
  const aSending = useOutbox().filter((v) => iRow && v.iRow === iRow && v.sPath === sPath).flatMap((v) => v.aPics.filter((x) => x.sGroup === sGroup))
  const aWait = aPending.filter((v) => v.sGroup === sGroup)

  const add = (pFiles) =>
    run(async () => {
      const aPics = []
      for (const vFile of pFiles) {
        const vPic = await shrinkImage(vFile)
        if (!vPic) throw new Error(t('picBad', { name: vFile.name }))
        vPic.sGroup = sGroup
        aPics.push(vPic)
      }
      if (!iRow) setPending((a) => [...a, ...aPics])
      else if (aPics.length) sendPictures({ sPath, iRow, sId, aPics, onFiles: setFiles })
    })

  // Tempel (Ctrl+V) masuk ke kotak yang aktif. Bila ada teksnya, misalnya sel Excel, dibiarkan menjadi tempel biasa.
  const fnAdd = useRef(add)
  useEffect(() => {
    fnAdd.current = add
  })
  useEffect(() => {
    if (!bEdit || !bActive) return
    function paste(e) {
      const aImages = [...(e.clipboardData?.files ?? [])].filter((v) => v.type.startsWith('image/'))
      if (!aImages.length || e.clipboardData.getData('text/plain')) return
      e.preventDefault()
      fnAdd.current(aImages)
    }
    document.addEventListener('paste', paste)
    return () => document.removeEventListener('paste', paste)
  }, [bEdit, bActive])

  const remove = (pFile) =>
    run(async () => {
      setFiles(await apiDelete(`${sPath}/files/${pFile.FileId}`))
      setOpen(null)
    })

  if (!bEdit && !aMine.length) return null
  return (
    <section
      className={`evidence ${bActive && bEdit ? 'is-active' : ''} ${bOver ? 'is-over' : ''}`}
      onPointerDown={onActive}
      onDragOver={(e) => {
        if (!bEdit) return
        e.preventDefault()
        setOver(true)
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault()
        setOver(false)
        if (bEdit) add([...e.dataTransfer.files])
      }}
    >
      <b>
        {sTitle} {aMine.length + aWait.length > 0 && <span className="text-muted">({aMine.length + aWait.length})</span>}
      </b>
      <div className="pics">
        {aMine.map((v, i) => (
          <button key={v.FileId} type="button" className="pic" title={v.Name} onClick={() => setOpen(i)}>
            <img src={apiUrl(`${sPath}/files/${v.FileId}?thumb=1`)} alt={v.Name} loading="lazy" />
            {v.Round > 1 && <span className="pic-round">{t('picRound', { n: v.Round })}</span>}
          </button>
        ))}
        {aWait.map((v) => (
          <PendingPicture key={v.sName + v.vBody.size} vPic={v} onRemove={() => setPending((a) => a.filter((x) => x !== v))} />
        ))}
        {aSending.map((v) => (
          <PendingPicture key={v.sName + v.vBody.size} vPic={v} />
        ))}
        {bEdit && (
          <label className="pic pic-add">
            <Icon sName="plus" />
            {bBusy ? t('wait') : t('picAdd')}
            <input
              type="file"
              accept="image/*"
              multiple
              className="sr-only"
              disabled={bBusy}
              onChange={(e) => {
                add([...e.target.files])
                e.target.value = ''
              }}
            />
          </label>
        )}
      </div>
      {bEdit && bActive && <p className="field-hint">{t(iRow ? 'picHint' : 'picHintNew')}</p>}
      <Notice>{sError}</Notice>
      {iOpen !== null && aMine[iOpen] && (
        <Lightbox
          aFiles={aMine}
          iOpen={iOpen}
          sPath={sPath}
          bBusy={bBusy}
          bDelete={bEdit && (bManage || isMine(vUser, aMine[iOpen].CreatedById, aMine[iOpen].CreatedBy))}
          onOpen={setOpen}
          onDelete={remove}
          onClose={() => {
            setError('')
            setOpen(null)
          }}
        />
      )}
    </section>
  )
}
