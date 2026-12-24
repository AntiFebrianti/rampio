// =========================
// SLIDE = daftar bentuk pada kertas 960 x 540 (16:9). Satu daftar digambar tiga kali: di layar (Slide.jsx), PDF (toPdf.js), dan PPT (toPptx.js),
// jadi isi dan letaknya selalu sama.
//   rect: x y w h fill round?      diamond: x y w h fill
//       line: x1 y1 x2 y2 color width dash?
//   text: x y w h s size bold color align (left | center | right). Selalu satu baris, di tengah tingginya.
// =========================
export const nW = 960
export const nH = 540
export const vINK = { ink: '#1b2330', muted: '#5d6878', line: '#d9dee6', soft: '#f3f5f9', white: '#ffffff' }
// Warna status di laporan selalu versi terang, apa pun tema layarnya. Sama dengan --c-s-* di styles/theme.css
export const vSTATUS = { DONE: '#1c9a5b', PROGRESS: '#3b7bf0', LATE: '#e0632a', UPCOMING: '#a9b1be' }

export const rect = (x, y, w, h, fill, round = 0) => ({ sKind: 'rect', x, y, w, h, fill, round })
export const diamond = (x, y, w, h, fill) => ({ sKind: 'diamond', x, y, w, h, fill })
export const line = (x1, y1, x2, y2, color, width = 1, dash = false) => ({ sKind: 'line', x1, y1, x2, y2, color, width, dash })
export const text = (x, y, w, h, s, { size = 11, bold = false, color = vINK.ink, align = 'left' } = {}) => ({ sKind: 'text', x, y, w, h, s: fit(clean(s), size, bold, w), size, bold, color, align })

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
