// =========================
// MENYESUAIKAN LOG DENGAN EXCEL (migrasi): nama field mengikuti judul kolom, kolom tanpa padanan menjadi field baru,
// dan field bawaan yang tidak ada di Excel disembunyikan. Aturannya sama dengan set_fields di backend/services/log/log_service.py
// =========================
const nLABEL = 40
export const nMAX_CUSTOM = 20

// Tidak ikut disembunyikan walaupun tidak ada di Excel: dipakai alur perbaikan dan retest setelah migrasi
const aKEEP = ['Actual', 'Remarks', 'Pic', 'TestDate', 'RaisedDate', 'SourceId', 'RetestStatus', 'PicSolving', 'Solution', 'FixedDate', 'RetestBy', 'RetestDate', 'RetestNote']

const clean = (s) => s.split(/\s+/).filter(Boolean).join(' ').slice(0, nLABEL).trim()

// Jenis field ditebak hanya bila SEMUA isinya cocok, supaya tidak ada baris yang ditolak karena tebakan
export function guessType(aValues) {
  const a = aValues.filter(Boolean)
  if (a.length && a.every((s) => /^\d{4}-\d{2}-\d{2}$/.test(s))) return 'DATE'
  if (a.length && a.every((s) => /^\d{1,9}([.,]\d{1,4})?$/.test(s) && !/^0\d/.test(s))) return 'NUMBER'
  return a.some((s) => s.length > 120 || s.includes('\n')) ? 'TEXT' : 'LINE'
}

// aFields = allFields(vLog). aNew = [{ sName, sType }] kolom yang menjadi field baru.
// Hasil: { body } untuk PUT /fields, dan aKeys = nama akhir tiap field baru (urutannya sama dengan aNew)
export function planFields({ vLog, aFields, vMap, headerOf, aNew, bRename, bHide }) {
  const aBase = aFields.filter((f) => f.sType && !f.bCustom)
  const vLabels = Object.fromEntries(aBase.map((f) => [f.sKey, f.sLabel]))
  const aAuto = aFields.filter((f) => !f.sType).map((f) => f.sLabel.toLowerCase()) // Issue ID, Final Status, ...
  const isTaken = (s, sSelf) =>
    aAuto.includes(s.toLowerCase()) ||
    Object.entries(vLabels).some(([k, x]) => k !== sSelf && x.toLowerCase() === s.toLowerCase()) || vLog.Custom.some((v) => v.Label.toLowerCase() === s.toLowerCase())
  if (bRename)
    for (const f of aBase) {
      const sName = f.sKey in vMap ? clean(headerOf(vMap[f.sKey])) : ''
      if (sName && !isTaken(sName, f.sKey)) vLabels[f.sKey] = sName
    }
  const aNames = []
  for (const v of aNew) {
    const sBase = clean(v.sName).slice(0, nLABEL - 3)
    let sName = isTaken(sBase) ? `Old ${sBase}`.slice(0, nLABEL - 3) : sBase
    const sFirst = sName
    for (let n = 2; isTaken(sName) || aNames.some((s) => s.toLowerCase() === sName.toLowerCase()); n++) sName = `${sFirst} ${n}`
    aNames.push(sName)
  }
  const aHidden = new Set(vLog.Hidden.filter((s) => !(s in vMap)))
  if (bHide) for (const f of aBase) if (!(f.sKey in vMap) && f.sNeed !== 'M' && !aKEEP.includes(f.sKey)) aHidden.add(f.sKey)
  return {
    aNames,
    body: { labels: vLabels, hidden: [...aHidden], custom: [...vLog.Custom, ...aNew.map((v, i) => ({ Key: '', Label: aNames[i], Type: v.sType, Options: [], Hidden: false }))] },
  }
}
