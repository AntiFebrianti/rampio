// =========================
// PEMBUAT ZIP kecil tanpa paket tambahan. Gambar sudah terkompres, jadi hanya disimpan apa adanya (metode STORE).
// =========================
const aCRC = Uint32Array.from({ length: 256 }, (_, n) => {
  for (let i = 0; i < 8; i++) n = n & 1 ? (n >>> 1) ^ 0xedb88320 : n >>> 1
  return n
})

function crc32(pBytes) {
  let n = 0xffffffff
  for (const b of pBytes) n = aCRC[(n ^ b) & 255] ^ (n >>> 8)
  return (n ^ 0xffffffff) >>> 0
}

// Tanda yang tidak boleh dipakai di nama file Windows diganti spasi
export const safeName = (s) =>
  s.replace(/[\\/:*?"<>|]/g, ' ').replace(/\s+/g, ' ').trim().replace(/\.+$/, '') || '-'

export default function makeZip() {
  const aParts = []
  const aIndex = []
  let nPos = 0

  function header(pSign, pMiddle, pName, pTail) {
    // pMiddle & pTail: [ukuran byte, nilai] berurutan
    const aNum = [[4, pSign], ...pMiddle, ...pTail]
    const vView = new DataView(new ArrayBuffer(aNum.reduce((n, v) => n + v[0], 0)))
    let i = 0
    for (const [nSize, nValue] of aNum) {
      if (nSize === 4) vView.setUint32(i, nValue, true)
      else vView.setUint16(i, nValue, true)
      i += nSize
    }
    return [vView.buffer, pName]
  }

  return {
    get nSize() {
      return nPos
    },
    add(pPath, pBytes, pDate) {
      const aName = new TextEncoder().encode(pPath)
      const nTime = (pDate.getHours() << 11) | (pDate.getMinutes() << 5) | (pDate.getSeconds() >> 1)
      const nDay = ((pDate.getFullYear() - 1980) << 9) | ((pDate.getMonth() + 1) << 5) | pDate.getDate()
      // versi, nama UTF-8, STORE, jam, tanggal, CRC, ukuran, ukuran, panjang nama, tambahan
      const aInfo = [[2, 20], [2, 0x800], [2, 0], [2, nTime], [2, nDay], [4, crc32(pBytes)], [4, pBytes.length], [4, pBytes.length], [2, aName.length], [2, 0]]
      aParts.push(...header(0x04034b50, aInfo, aName, []), pBytes)
      aIndex.push(...header(0x02014b50, [[2, 20], ...aInfo], aName, [[2, 0], [2, 0], [2, 0], [4, 0], [4, nPos]]))
      nPos += 30 + aName.length + pBytes.length
    },
    finish() {
      const nIndex = aIndex.reduce((n, v) => n + v.byteLength, 0)
      const nCount = aIndex.length / 2
      const [vEnd] = header(0x06054b50, [[2, 0], [2, 0], [2, nCount], [2, nCount], [4, nIndex], [4, nPos]], null, [[2, 0]])
      return new Blob([...aParts, ...aIndex, vEnd], { type: 'application/zip' })
    },
  }
}
