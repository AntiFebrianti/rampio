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
