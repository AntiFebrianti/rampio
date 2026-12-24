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
export const saveLang = (pLang) => writeLocal('DFM_LANG_PICK', pLang)
