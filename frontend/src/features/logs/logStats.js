// =========================
// ANGKA RINGKASAN SEBUAH LOG, dipakai Overview dan sidebar. Setiap data masuk tepat satu kelompok, jadi jumlahnya selalu = Total.
// =========================
export const aGROUPS = [
  { sKey: 'nPassed', sText: 'groupPassed', sColor: 'pass' },
  { sKey: 'nWaiting', sText: 'groupWaiting', sColor: 'wait' }, // sudah DONE, belum dinyatakan lulus
  { sKey: 'nProblem', sText: 'groupProblem', sColor: 'problem' },
  { sKey: 'nUntested', sText: 'groupUntested', sColor: 'none' }, // hanya log tes
  { sKey: 'nClosed', sText: 'groupClosed', sColor: 'closed' },
]

export function logStats(vLog) {
  const get = (...aStatus) => aStatus.reduce((n, s) => n + (vLog.Counts[s] ?? 0), 0)
  const nUntested = vLog.IsTest ? get('OPEN') : 0
  const vOut = { nPassed: get('PASSED'), nWaiting: get('DONE'), nUntested, nClosed: get('CLOSED') }
  return { ...vOut, nProblem: vLog.Total - vOut.nPassed - vOut.nWaiting - nUntested - vOut.nClosed }
}

export const sumStats = (aStats) => Object.fromEntries(aGROUPS.map(({ sKey }) => [sKey, aStats.reduce((n, v) => n + v[sKey], 0)]))

// CLOSED = tidak akan dikerjakan, jadi tidak ikut dihitung. Dibulatkan ke bawah supaya 99,6% tidak tampil sebagai 100%.
export function passRate(vStats) {
  const nWorked = vStats.nPassed + vStats.nWaiting + vStats.nProblem + vStats.nUntested
  return nWorked ? Math.floor((vStats.nPassed / nWorked) * 100) : null
}
