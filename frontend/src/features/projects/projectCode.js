// =========================
// USULAN KODE PROJECT (2-5 huruf besar / angka). Yang sudah dipakai project lain dilewati.
// defenders -> DEF, lalu DFN (huruf mati, supaya tidak mirip DEF), DFND, DEF2, DEF3, ...
// =========================
export const cleanCode = (s) => s.toUpperCase().replace(/[^A-Z0-9]/g, '').replace(/^[0-9]+/, '')

export function suggestCode(pName, pTaken) {
  const sName = cleanCode(pName)
  if (sName.length < 2) return sName
  const sHard = sName[0] + sName.slice(1).replace(/[AEIOU]/g, '')
  const sShort = sName.slice(0, 3)
  const aIdeas = [sShort, sHard.slice(0, 3), sHard.slice(0, 4), ...Array.from({ length: 98 }, (_, i) => `${sShort}${i + 2}`)]
  return aIdeas.find((s) => s.length >= 2 && !pTaken.includes(s)) ?? ''
}
