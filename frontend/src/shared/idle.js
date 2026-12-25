// =========================
// KAPAN USER TERAKHIR AKTIF (klik, ketik, gulir, sentuh), dihitung bersama untuk semua tab.
// Server yang menentukan sesi habis. Di sini hanya memberi tahu server bahwa user masih aktif.
// =========================
import { readLocal, writeLocal } from './storage.js'

export const nIDLE = 60 * 60_000 // harus sama dengan nIDLE_MINUTES di backend/core/security.py
export const nWARN = 5 * 60_000 // peringatan muncul sebelum habis
const nFRESH = 60_000
const sKEY = 'DFM_ACTIVE'
let nLast = Date.now()
let nSaved = 0

function touched() {
  nLast = Date.now()
  if (nLast - nSaved < 5000) return
  nSaved = nLast
  writeLocal(sKEY, String(nLast))
}
for (const s of ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart']) window.addEventListener(s, touched, { passive: true, capture: true })

export const markActive = () => {
  nSaved = 0
  touched()
}
export const idleFor = () => Date.now() - Math.max(nLast, Number(readLocal(sKEY)) || 0)
export const isActive = () => idleFor() < nFRESH
// Pengambilan data berkala. Tab yang dibiarkan terbuka lebih dari 2 menit cukup sekali semenit, supaya jatah server tidak habis oleh layar yang tidak dipakai
export const isDue = (pLast) => idleFor() < 2 * nFRESH || Date.now() - pLast >= nFRESH - 1000
