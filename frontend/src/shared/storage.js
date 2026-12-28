// Penyimpanan ringan di browser (tema, bahasa, waktu aktif). Tidak pernah menyimpan data rahasia.
export function readLocal(pKey) {
  try {
    return localStorage.getItem(pKey)
  } catch {
    return null
  }
}

export function writeLocal(pKey, pValue) {
  try {
    localStorage.setItem(pKey, pValue)
  } catch {
    /* mode privat: abaikan */
  }
}

// Hanya bahasa yang dipilih user yang disimpan, jadi yang belum pernah memilih selalu mendapat Bahasa Inggris
export const savedLang = () => (readLocal('DFM_LANG_PICK') === 'ID' ? 'ID' : 'EN')
// Tata letak yang terakhir dipakai. Ikut dilupakan saat keluar, bersama ingatan tampilan (sticky.js)
export function clearView() {
  try {
    Object.keys(localStorage)
      .filter((s) => /^DFM_(VIEW|ROWS|PLAN_|PROJ_|PICK_)/.test(s))
      .forEach((s) => localStorage.removeItem(s))
  } catch {
    /* abaikan */
  }
}

export const saveLang = (pLang) => writeLocal('DFM_LANG_PICK', pLang)
