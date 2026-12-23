// =========================
// TEST STEPS disimpan sebagai satu teks: daftar bernomor dulu, lalu baris kosong, lalu penjelasan.
// =========================
export function parseSteps(pText) {
  const aList = []
  const aRest = []
  for (const sLine of (pText ?? '').split('\n')) {
    const vMatch = !aRest.length && /^\s*\d+[.)]\s+(.*)$/.exec(sLine)
    if (vMatch) aList.push(vMatch[1])
    else if (sLine.trim() || aRest.length) aRest.push(sLine)
  }
  const sDescription = aRest.join('\n').trim()
  return { sMode: aList.length && sDescription ? 'BOTH' : sDescription ? 'TEXT' : 'LIST', aList: aList.length ? aList : [''], sDescription }
}

export function joinSteps({ sMode, aList, sDescription }) {
  const sList = sMode === 'TEXT' ? '' : aList.map((s) => s.trim()).filter(Boolean).map((s, i) => `${i + 1}. ${s}`).join('\n')
  return [sList, sMode === 'LIST' ? '' : sDescription.trim()].filter(Boolean).join('\n\n')
}
