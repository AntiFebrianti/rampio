// =========================
// PENGIRIMAN GAMBAR DI BELAKANG LAYAR: form boleh ditutup, gambar tetap dikirim (tiga sekaligus).
// Yang gagal disimpan di sini sampai dicoba lagi atau dibuang, jadi tidak hilang diam-diam.
// =========================
import { useSyncExternalStore } from 'react'
import { apiUpload } from '../../shared/api.service.js'
import { uploadPath } from './shrink.js'

const nAT_ONCE = 3
const aListeners = new Set()
let aJobs = [] // { iJob, sPath, iRow, sId, aPics (belum terkirim), nTotal, bBusy, sError, onFiles }
let iNext = 1

const warnClose = (e) => e.preventDefault()

function change(pJobs) {
  aJobs = pJobs
  // Menutup tab saat gambar belum terkirim: browser bertanya dulu
  if (aJobs.length) window.addEventListener('beforeunload', warnClose)
  else window.removeEventListener('beforeunload', warnClose)
  aListeners.forEach((fn) => fn())
}

const patch = (iJob, fnNew) => change(aJobs.map((v) => (v.iJob === iJob ? { ...v, ...fnNew(v) } : v)))

async function work(pJob) {
  const aQueue = [...pJob.aPics]
  let nBest = 0
  let sError = ''
  async function next() {
    for (let vPic = aQueue.shift(); vPic; vPic = aQueue.shift()) {
      try {
        const aFiles = await apiUpload(uploadPath(pJob.sPath, pJob.iRow, vPic), vPic.vBody)
        patch(pJob.iJob, (v) => ({ aPics: v.aPics.filter((x) => x !== vPic) }))
        if (aFiles.length > nBest) pJob.onFiles(aFiles) // jawaban yang datang terlambat tidak menimpa yang lebih lengkap
        nBest = Math.max(nBest, aFiles.length)
      } catch (vErr) {
        sError = vErr.message
      }
    }
  }
  await Promise.all(Array.from({ length: nAT_ONCE }, next))
  if (sError) patch(pJob.iJob, () => ({ bBusy: false, sError }))
  else change(aJobs.filter((v) => v.iJob !== pJob.iJob))
}

// onFiles menerima daftar gambar terbaru di baris itu setiap ada yang terkirim
export function sendPictures({ sPath, iRow, sId, aPics, onFiles }) {
  const vJob = { iJob: iNext++, sPath, iRow, sId, aPics, nTotal: aPics.length, bBusy: true, sError: '', onFiles }
  change([...aJobs, vJob])
  work(vJob)
}

export function retryJob(iJob) {
  patch(iJob, () => ({ bBusy: true, sError: '' }))
  work(aJobs.find((v) => v.iJob === iJob))
}

export const dropJob = (iJob) => change(aJobs.filter((v) => v.iJob !== iJob))

export function useOutbox() {
  return useSyncExternalStore(
    (fn) => {
      aListeners.add(fn)
      return () => aListeners.delete(fn)
    },
    () => aJobs,
  )
}
