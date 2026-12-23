// Memilih ID data lain dari daftar, jadi tidak perlu diketik dan tidak salah rujuk. Bisa dicari menurut ID, judul, atau status.
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import Combo from '../../shared/Combo.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'

// sPath: alamat daftar pilihannya (issue-options, atau logs/KODE/sources)
export default function LinkPicker({ iProject, sPath, sSelf, ...vProps }) {
  const { t } = usePrefs()
  const [aItems, setItems] = useState([])

  useEffect(() => {
    if (vProps.disabled) return // hanya menampilkan ID-nya
    let bOld = false
    apiFetch(`/projects/${iProject}/${sPath}`)
      .then((a) => !bOld && setItems(a.filter((v) => v.Id !== sSelf)))
      .catch(() => {}) // daftar kosong; ID yang sudah terpilih tetap tampil
    return () => {
      bOld = true
    }
  }, [iProject, sPath, sSelf, vProps.disabled])

  return <Combo {...vProps} bStrict placeholder={t('pickId')} aOptions={aItems.map((v) => v.Id)} vNotes={Object.fromEntries(aItems.map((v) => [v.Id, `${v.Title} (${v.Status})`]))} />
}
