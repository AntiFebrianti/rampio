// =========================
// WARNA PROJECT. Tulisan di atasnya menyesuaikan sendiri supaya tetap terbaca, apa pun warnanya.
// =========================
// Urutannya harus sama dengan aCOLORS di backend/services/project/project_service.py
export const aPRESETS = ['#2563eb', '#0b7d57', '#8142cf', '#b4500b', '#0c7288', '#b02468', '#dc2626', '#ca8a04', '#4d7c0f', '#475569']
const aCARDS = ['#ffffff', '#171b23'] // warna kartu di tema terang & gelap (styles/theme.css)
const nMIN_SEEN = 1.8 // di bawah ini garis dan ikonnya menyatu dengan latar
const nSIMILAR = 60

export const toRgb = (sHex) => [1, 3, 5].map((i) => parseInt(sHex.slice(i, i + 2), 16))
export const toHex = (aRgb) => `#${aRgb.map((n) => n.toString(16).padStart(2, '0')).join('')}`

function light(sHex) {
  const [r, g, b] = toRgb(sHex).map((n) => (n / 255 <= 0.03928 ? n / 255 / 12.92 : ((n / 255 + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

export function contrast(sA, sB) {
  const [nLow, nHigh] = [light(sA), light(sB)].sort((a, b) => a - b)
  return (nHigh + 0.05) / (nLow + 0.05)
}

// Dipasang sebagai style di elemen terluar project
export const colorStyle = (sHex) => ({ '--p': sHex, '--p-ink': contrast(sHex, '#ffffff') >= 4.5 ? '#ffffff' : contrast(sHex, '#ffffff') > contrast(sHex, '#000000') ? '#ffffff' : '#000000' })

export const inkRatio = (sHex) => contrast(sHex, colorStyle(sHex)['--p-ink'])

// Hampir putih atau hampir hitam: hilang di salah satu tema
export const isSeen = (sHex) => aCARDS.every((s) => contrast(sHex, s) >= nMIN_SEEN)

export const isSimilar = (sA, sB) => Math.hypot(...toRgb(sA).map((n, i) => n - toRgb(sB)[i])) < nSIMILAR
