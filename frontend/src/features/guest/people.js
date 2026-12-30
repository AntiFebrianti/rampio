// =========================
// MEMBACA DAFTAR EMAIL yang ditempel dari Excel, chat, atau aplikasi email.
// Pemisahnya bebas: koma, titik koma, spasi, tab, atau baris baru. Nama boleh ikut: "Budi <budi@contoh.com>", atau kolom Nama dan Email.
// =========================
export const nMAX_PEOPLE = 200
const reEMAIL = /^[^@\s<>"']+@[^@\s<>"']+\.[A-Za-z]{2,}$/ // sama dengan clean_email di backend
const reTOKEN = /[^\s<>,;"'()[\]|]+/g

// Kolom pertama yang berisi huruf, tanpa nomor urut di depannya
function nameIn(pText) {
  const sCell = pText.split(/[\t,;|]/).find((s) => /\p{L}/u.test(s)) ?? ''
  return sCell
    .replace(/^[\s\d.\-•*)]+/, '')
    .replace(/[<>()"':[\]]/g, ' ')
    .replace(/\s+/g, ' ')
    .slice(0, 40)
    .replace(/^[\s-]+|[\s-]+$/g, '')
}

// Hasil: { aGood: [{ Email, Name }], aBad: [teks], nTwice }
export function readPeople(pText) {
  const vGood = new Map()
  const aBad = []
  let nTwice = 0
  // "Santoso, Budi" <budi@contoh.com> dari Outlook: koma di dalam tanda petik bukan pemisah
  for (const sLine of pText.replace(/"([^"\n]*)"/g, (_, s) => s.replaceAll(',', ' ')).split(/[\r\n]+/)) {
    let nFrom = 0
    const aFound = [...sLine.matchAll(reTOKEN)].filter((m) => m[0].includes('@'))
    for (const m of aFound) {
      const sEmail = m[0].replace(/^mailto:/i, '').replace(/[.:]+$/, '').toLowerCase()
      const sBefore = sLine.slice(nFrom, m.index).replace(/^[\s>,;]+/, '')
      nFrom = m.index + m[0].length
      // Di Excel, kolom nama bisa ada setelah kolom email
      const sName = nameIn(sBefore) || (aFound.length === 1 && sLine.slice(nFrom).startsWith('\t') ? nameIn(sLine.slice(nFrom)) : '')
      if (!reEMAIL.test(sEmail) || sEmail.length > 150) aBad.push(m[0])
      else if (vGood.has(sEmail)) nTwice++
      else vGood.set(sEmail, { Email: sEmail, Name: sName })
    }
  }
  return { aGood: [...vGood.values()], aBad, nTwice }
}
