// =========================
// GANTI BAHASA = simpan ke akun, lalu MUAT ULANG halaman, supaya teks dari server dan data yang sudah dimuat ikut berganti. Standar AntiasTech bagian 2.
// Tab, filter, dan posisi gulir kembali sendiri lewat sticky.js dan scrollMemory.js.
// =========================
import { apiPut } from './api.service.js'
import { saveLang } from './storage.js'

const aWork = new Set() // pekerjaan yang harus selesai sebelum dimuat ulang, misalnya konsep laporan
export function beforeReload(fnWork) {
  aWork.add(fnWork)
  return () => aWork.delete(fnWork)
}

// Isian yang diketik dan belum disimpan. Kotak cari, tanggal penyaring, dan laporan (tersimpan sendiri) tidak dihitung.
const aTyped = new Set()
const sFREE = 'input[type=search], .date-range *, .report-period *, .report-work *'
document.addEventListener('input', (e) => !e.target.matches?.(sFREE) && aTyped.add(e.target), true)
export function hasTyped() {
  for (const v of aTyped) if (!v.isConnected) aTyped.delete(v)
  return aTyped.size > 0
}

export async function changeLang(sLang, vPrefs) {
  await Promise.all([...aWork].map((fn) => fn())).catch(() => {})
  if (vPrefs) await apiPut('/auth/prefs', { ...vPrefs, lang: sLang }).catch(() => {}) // gagal: pilihan tetap berlaku di browser ini
  saveLang(sLang)
  location.reload()
}
