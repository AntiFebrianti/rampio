// =========================
// INGATAN TAMPILAN (sessionStorage), standar AntiasTech bagian 5. Tab, filter, urutan, pencarian, halaman tabel, kartu terbuka, dan posisi gulir.
// Pindah menu lalu kembali: persis seperti yang terakhir dibuka. Dihapus saat keluar, sesi habis, atau browser ditutup. Isian form tidak ikut diingat.
// useSticky(kunci, awal) = seperti useState. Kunci selalu ditambah alamat halamannya, jadi tiap project dan tiap log punya ingatan sendiri.
// =========================
import { useCallback, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { clearView } from './storage.js'

const sPFX = 'dfm.ui:'
const sWHO = 'dfm.who'
const resolve = (v) => (typeof v === 'function' ? v() : v)

export function readSticky(sKey, vFirst) {
  try {
    const s = sessionStorage.getItem(sPFX + sKey)
    if (s !== null) return JSON.parse(s)
  } catch {
    /* penyimpanan browser tidak tersedia, atau isinya rusak */
  }
  return resolve(vFirst)
}

export function writeSticky(sKey, v) {
  try {
    sessionStorage.setItem(sPFX + sKey, JSON.stringify(v))
  } catch {
    /* penyimpanan browser tidak tersedia: berlaku sampai halaman berpindah */
  }
}

export function useSticky(sName, vFirst) {
  const { pathname } = useLocation()
  const [sKey] = useState(`${pathname}|${sName}`) // tetap memakai alamat saat dibuka, walaupun alamatnya berganti sebelum komponennya hilang
  const [v, setV] = useState(() => readSticky(sKey, vFirst))
  const set = useCallback(
    (x) =>
      setV((vOld) => {
        const vNew = typeof x === 'function' ? x(vOld) : x
        writeSticky(sKey, vNew)
        return vNew
      }),
    [sKey],
  )
  return [v, set]
}

export function clearSticky() {
  try {
    Object.keys(sessionStorage)
      .filter((s) => s.startsWith(sPFX) || s === sWHO)
      .forEach((s) => sessionStorage.removeItem(s))
  } catch {
    /* abaikan */
  }
  clearView()
}

// Orang lain masuk di tab yang sama: ingatan pemakai sebelumnya tidak ikut terlihat
export function stickyFor(iUser) {
  try {
    const s = sessionStorage.getItem(sWHO)
    if (s && s !== String(iUser)) clearSticky()
    sessionStorage.setItem(sWHO, String(iUser))
  } catch {
    /* abaikan */
  }
}
