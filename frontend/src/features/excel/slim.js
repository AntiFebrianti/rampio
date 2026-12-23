// =========================
// MEMBUANG GAMBAR DARI FILE .xlsx SEBELUM DIKIRIM. Screenshot sering memakan 99% ukuran file, sedangkan yang diimport hanya teks.
// .xlsx adalah file zip: isinya disalin apa adanya, kecuali gambar yang diganti file kosong. File asli di komputer tidak berubah.
// =========================
const nEND = 0x06054b50
const nCENTRAL = 0x02014b50
const nLOCAL = 0x04034b50
const reDROP = /^xl\/(media|embeddings)\//

function readEntries(vView) {
  let iEnd = vView.byteLength - 22
  while (iEnd >= 0 && vView.getUint32(iEnd, true) !== nEND) iEnd--
  if (iEnd < 0) return null
  const aOut = []
  let i = vView.getUint32(iEnd + 16, true)
  for (let n = vView.getUint16(iEnd + 10, true); n > 0; n--) {
    if (vView.getUint32(i, true) !== nCENTRAL) return null
    const nName = vView.getUint16(i + 28, true)
    const iLocal = vView.getUint32(i + 42, true)
    if (vView.getUint32(iLocal, true) !== nLOCAL) return null
    const aName = new Uint8Array(vView.buffer, i + 46, nName)
    aOut.push({
      aName,
      sName: new TextDecoder().decode(aName),
      nFlag: vView.getUint16(i + 8, true) & 0x0806, // tanpa "data descriptor", karena ukurannya ditulis langsung
      nMethod: vView.getUint16(i + 10, true),
      nCrc: vView.getUint32(i + 16, true),
      nPacked: vView.getUint32(i + 20, true),
      nSize: vView.getUint32(i + 24, true),
      iData: iLocal + 30 + vView.getUint16(iLocal + 26, true) + vView.getUint16(iLocal + 28, true),
    })
    i += 46 + nName + vView.getUint16(i + 30, true) + vView.getUint16(i + 32, true)
  }
  return aOut
}

function header(pEntry, pOffset) {
  const bCentral = pOffset !== null
  const vView = new DataView(new ArrayBuffer(bCentral ? 46 : 30))
  let i = 0
  const u16 = (n) => { vView.setUint16(i, n, true); i += 2 }
  const u32 = (n) => { vView.setUint32(i, n, true); i += 4 }
  u32(bCentral ? nCENTRAL : nLOCAL)
  if (bCentral) u16(20)
  u16(20)
  u16(pEntry.nFlag)
  u16(pEntry.nMethod)
  u32(0x00210000) // tanggal file di dalam zip tidak dipakai
  u32(pEntry.nCrc)
  u32(pEntry.nPacked)
  u32(pEntry.nSize)
  u16(pEntry.aName.length)
  u16(0)
  if (bCentral) {
    u16(0)
    u32(0)
    u32(0)
    u32(pOffset)
  }
  return new Uint8Array(vView.buffer)
}

// { vBody, nPictures }. File yang bukan zip dikirim apa adanya, supaya server yang memberi pesan.
export async function slimXlsx(pFile) {
  const vBuffer = await pFile.arrayBuffer()
  let aEntries = null
  try {
    aEntries = readEntries(new DataView(vBuffer))
  } catch {
    /* susunan zip tidak dikenal */
  }
  const nPictures = aEntries?.filter((v) => v.sName.startsWith('xl/media/')).length ?? 0
  if (!nPictures) return { vBody: vBuffer, nPictures: 0 }

  const aParts = []
  const aCentral = []
  let nAt = 0
  const add = (a, aList) => { aList.push(a); return a.length }
  let nCentral = 0
  for (const v of aEntries) {
    const vEntry = reDROP.test(v.sName) ? { ...v, nMethod: 0, nCrc: 0, nPacked: 0, nSize: 0 } : v
    nCentral += add(header(vEntry, nAt), aCentral) + add(v.aName, aCentral)
    nAt += add(header(vEntry, null), aParts) + add(v.aName, aParts) + add(new Uint8Array(vBuffer, v.iData, vEntry.nPacked), aParts)
  }
  const vEnd = new DataView(new ArrayBuffer(22))
  vEnd.setUint32(0, nEND, true)
  vEnd.setUint16(8, aEntries.length, true)
  vEnd.setUint16(10, aEntries.length, true)
  vEnd.setUint32(12, nCentral, true)
  vEnd.setUint32(16, nAt, true)
  return { vBody: new Blob([...aParts, ...aCentral, new Uint8Array(vEnd.buffer)]), nPictures }
}
