// =========================
// SLIDE = daftar bentuk pada kertas 960 x 540 (16:9). Satu daftar digambar tiga kali: di layar (Slide.jsx), PDF (toPdf.js), dan PPT (toPptx.js),
// jadi isi dan letaknya selalu sama.
//   rect: x y w h fill round? stroke? alpha?      diamond: x y w h fill      line: x1 y1 x2 y2 color width dash?      path: x y w h fill aPath
//   image: x y w h iImage (nomor gambar di server, isinya dari images.js)      para: seperti text, tetapi beberapa baris (aText) dari atas
//   text: x y w h s size bold color align (left | center | right). Selalu satu baris, di tengah tingginya.
// =========================
export const nW = 960
export const nH = 540
export const vINK = { ink: '#1b2330', muted: '#5d6878', line: '#d9dee6', soft: '#f3f5f9', white: '#ffffff' }
// Warna status di laporan selalu versi terang, apa pun tema layarnya. Sama dengan --c-s-* di styles/theme.css
export const vSTATUS = { DONE: '#1c9a5b', PROGRESS: '#3b7bf0', LATE: '#e0632a', UPCOMING: '#a9b1be' }

export const rect = (x, y, w, h, fill, round = 0, vMore) => ({ sKind: 'rect', x, y, w, h, fill, round, ...vMore })
export const circle = (cx, cy, r, fill) => rect(cx - r, cy - r, 2 * r, 2 * r, fill, r)
export const image = (x, y, w, h, iImage) => ({ sKind: 'image', x, y, w, h, iImage })
// aPath: ['M', x, y], ['L', x, y], ['C', x1, y1, x2, y2, x, y]. Selalu tertutup.
export const path = (x, y, w, h, fill, aPath) => ({ sKind: 'path', x, y, w, h, fill, aPath })
export const diamond = (x, y, w, h, fill) => ({ sKind: 'diamond', x, y, w, h, fill })
// Potongan lingkaran dari pusatnya. 0 = jam 12, 0.25 = jam 3, searah jarum jam.
export function pie(cx, cy, r, nFrom, nTo, fill) {
  const at = (n) => [cx + r * Math.sin(n * 2 * Math.PI), cy - r * Math.cos(n * 2 * Math.PI)]
  const aPath = [['M', cx, cy], ['L', ...at(nFrom)]]
  const nParts = Math.max(1, Math.ceil((nTo - nFrom) * 4))
  const nStep = (nTo - nFrom) / nParts
  const k = (4 / 3) * Math.tan((nStep * Math.PI) / 2) // jarak titik kendali supaya lengkungnya bulat
  for (let i = 0; i < nParts; i += 1) {
    const a = nFrom + i * nStep
    const [x0, y0] = at(a)
    const [x1, y1] = at(a + nStep)
    aPath.push(['C', x0 - k * (y0 - cy), y0 + k * (x0 - cx), x1 + k * (y1 - cy), y1 - k * (x1 - cx), x1, y1])
  }
  return path(cx - r, cy - r, 2 * r, 2 * r, fill, aPath)
}
export const line = (x1, y1, x2, y2, color, width = 1, dash = false) => ({ sKind: 'line', x1, y1, x2, y2, color, width, dash })
export const text = (x, y, w, h, s, { size = 11, bold = false, color = vINK.ink, align = 'left' } = {}) => ({ sKind: 'text', x, y, w, h, s: fit(clean(s), size, bold, w), size, bold, color, align })

export const para = (x, y, w, aText, { size = 11, lead = size * 1.35, bold = false, color = vINK.ink, align = 'left' } = {}) => ({ sKind: 'para', x, y, w, h: aText.length * lead, aText, size, lead, bold, color, align })

// Teks panjang menjadi beberapa baris selebar w. Baris baru yang diketik tetap dipakai. Lewat nMax baris: dipotong dengan ...
export function wrap(s, w, size = 11, bold = false, nMax = 40) {
  const aOut = []
  for (const sLine of String(s ?? '').split('\n')) {
    let sNow = ''
    for (let sWord of clean(sLine).split(' ')) {
      while (widthOf(sWord, size, bold) > w && sWord.length > 1) {
        // satu kata yang lebih lebar dari kolomnya, misalnya alamat website
        let n = sWord.length - 1
        while (n > 1 && widthOf(sWord.slice(0, n), size, bold) > w) n -= 1
        if (sNow) aOut.push(sNow)
        aOut.push(sWord.slice(0, n))
        sNow = ''
        sWord = sWord.slice(n)
      }
      const sTry = sNow ? `${sNow} ${sWord}` : sWord
      if (sNow && widthOf(sTry, size, bold) > w) {
        aOut.push(sNow)
        sNow = sWord
      } else sNow = sTry
    }
    aOut.push(sNow)
  }
  while (aOut.length && !aOut.at(-1)) aOut.pop()
  return aOut.length > nMax ? [...aOut.slice(0, nMax - 1), fit(`${aOut[nMax - 1]} ${aOut[nMax]}...`, size, bold, w)] : aOut
}

// Huruf bawaan PDF hanya mengenal aksara Latin. Tanda lain diganti supaya tidak menjadi tulisan rusak.
const clean = (s) => String(s).replace(/[\u2018\u2019]/g, "'").replace(/[\u201c\u201d]/g, '"').replace(/[^\u0020-\u007e\u00a0-\u00ff\u2013\u2014\u2026]/gu, '').replace(/\s+/g, ' ').trim()

let vPen
export function widthOf(s, nSize, bBold) {
  vPen ??= document.createElement('canvas').getContext('2d')
  vPen.font = `${bBold ? 'bold ' : ''}100px Arial, Helvetica, sans-serif`
  return (vPen.measureText(s).width * nSize) / 100
}

// Teks yang tidak muat dipotong dengan ...
function fit(s, nSize, bBold, nWidth) {
  if (widthOf(s, nSize, bBold) <= nWidth) return s
  let n = s.length
  while (n > 1 && widthOf(`${s.slice(0, n).trimEnd()}...`, nSize, bBold) > nWidth) n -= 1
  return `${s.slice(0, n).trimEnd()}...`
}

// Campuran warna dengan putih, untuk batang rencana dan latar judul
export const tint = (sHex, nPart) => `#${[1, 3, 5].map((i) => Math.round(255 - (255 - parseInt(sHex.slice(i, i + 2), 16)) * nPart).toString(16).padStart(2, '0')).join('')}`
