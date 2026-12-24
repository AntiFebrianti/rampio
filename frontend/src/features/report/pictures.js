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

// Logo tetap transparan (PNG). Foto dipotong menjadi 16:9 (JPG). Hasil: { vBlob, nWide, nHigh }, atau null bila bukan gambar.
export async function shrink(vFile, bPhoto) {
  let vBitmap
  try {
    vBitmap = await createImageBitmap(vFile)
  } catch {
    return null
  }
  const vCanvas = document.createElement('canvas')
  const vInk = vCanvas.getContext('2d')
  const { width: w, height: h } = vBitmap
  if (bPhoto) {
    const n = Math.min(1600, w, (h * 16) / 9)
    ;[vCanvas.width, vCanvas.height] = [Math.round(n), Math.round((n * 9) / 16)]
    const nScale = Math.max(vCanvas.width / w, vCanvas.height / h)
    vInk.fillStyle = '#ffffff'
    vInk.fillRect(0, 0, vCanvas.width, vCanvas.height)
    vInk.drawImage(vBitmap, (vCanvas.width - w * nScale) / 2, (vCanvas.height - h * nScale) / 2, w * nScale, h * nScale)
  } else {
    const nScale = Math.min(1, 640 / w, 240 / h)
    ;[vCanvas.width, vCanvas.height] = [Math.max(1, Math.round(w * nScale)), Math.max(1, Math.round(h * nScale))]
    vInk.drawImage(vBitmap, 0, 0, vCanvas.width, vCanvas.height)
  }
  vBitmap.close()
  const vBlob = await new Promise((done) => vCanvas.toBlob(done, bPhoto ? 'image/jpeg' : 'image/png', 0.8))
  return { vBlob, nWide: vCanvas.width, nHigh: vCanvas.height }
}
