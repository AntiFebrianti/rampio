import { cleanCode } from '../logs/logTypes.js'

// Kode dari nama: Checkpoint -> CHE, lalu CHE2 bila sudah dipakai
export function freeCode(sName, aLogs) {
  const sBase = cleanCode(sName.replace(/^log\s+/i, '')).slice(0, 3)
  if (sBase.length < 2) return ''
  for (let n = 1; n < 100; n += 1) {
    const s = n === 1 ? sBase : `${sBase}${n}`
    if (!aLogs.some((v) => v.Code === s)) return s
  }
  return ''
}
