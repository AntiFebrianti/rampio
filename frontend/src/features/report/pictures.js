// =========================
// GAMBAR LAPORAN: mengecilkan sebelum diunggah, dan memuatnya sebagai data URL supaya bisa dipakai di layar, PDF, dan PPT
// =========================
import { useEffect, useMemo, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'

const vLOADED = new Map() // alamat -> data URL. Isi satu nomor gambar tidak pernah berubah

const toDataUrl = (vBlob) =>
  new Promise((done, fail) => {
    const vReader = new FileReader()
    vReader.onload = () => done(vReader.result)
    vReader.onerror = fail
    vReader.readAsDataURL(vBlob)
  })

// { nomor: data URL }. Yang gagal dimuat dilewati, halamannya tetap tampil.
export function usePictures(iProject, aIds) {
  const sIds = [...new Set(aIds)].sort((a, b) => a - b).join(',')
  const [, redraw] = useState(0)
  const path = (s) => `/projects/${iProject}/reports/images/${s}`
  useEffect(() => {
    let bGone = false
    const aNeed = sIds.split(',').filter((s) => s && !vLOADED.has(path(s)))
    if (!aNeed.length) return
    Promise.allSettled(aNeed.map(async (s) => vLOADED.set(path(s), await toDataUrl((await apiFetch(path(s), { bFile: true })).vBlob)))).then(() => !bGone && redraw((n) => n + 1))
    return () => {
      bGone = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [iProject, sIds])
  const sReady = sIds.split(',').filter((s) => s && vLOADED.has(path(s))).join(',')
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const vPictures = useMemo(() => Object.fromEntries(sReady.split(',').filter(Boolean).map((s) => [s, vLOADED.get(path(s))])), [iProject, sReady])
  return { vPictures, bReady: sReady === sIds }
}
export const pictureIds = (aSlides) => aSlides.flat().filter((v) => v.sKind === 'image').map((v) => v.iImage)
