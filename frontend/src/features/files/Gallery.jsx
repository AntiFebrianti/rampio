// Melihat gambar sebuah data langsung dari tabel, tanpa membuka form
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import { useToast } from '../../shared/ToastContext.jsx'
import Lightbox from './Lightbox.jsx'

export default function Gallery({ sPath, vRow, onClose }) {
  const toast = useToast()
  const [aFiles, setFiles] = useState([])
  const [iOpen, setOpen] = useState(0)
  useEffect(() => {
    let bLive = true
    apiFetch(`${sPath}/${vRow.RowId}/files`).then(
      (a) => bLive && (a.length ? setFiles(a) : onClose()),
      (e) => {
        if (!bLive) return
        toast(e.message, 'error')
        onClose()
      },
    )
    return () => {
      bLive = false
    }
  }, [sPath, vRow.RowId, onClose, toast])
  if (!aFiles.length) return null
  return <Lightbox aFiles={aFiles} iOpen={iOpen} sPath={sPath} onOpen={setOpen} onClose={onClose} />
}
