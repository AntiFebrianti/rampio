// Label berwarna dan tabel untuk halaman laporan (periodSlides.js)
import { line, para, rect, text, widthOf, wrap } from './canvas.js'

const nBOTTOM = 490

export const pillWidth = (s, n = 9) => widthOf(s, n, true) + 16
export function pill(a, vTheme, x, y, s, sColor, w = pillWidth(s)) {
  const [sInk, sBack, sLine] = vTheme.vPills[sColor]
  a.push(rect(x, y, w, 17, sBack, 8.5, sLine && { stroke: sLine }), text(x + 4, y, w - 8, 17, s, { size: 9, bold: true, color: sInk, align: 'center' }))
}

// =========================
// TABEL: teks panjang turun baris, dan halaman baru dibuat sendiri bila penuh
// aCols = [{ s, w, cell(baris, nomor) }]. cell -> teks, atau [{ s, bold?, muted?, color? }] untuk beberapa bagian, atau { sPill, sColor }
// =========================
export function table(vCtx, sTitle, sSub, aCols, aRows, { sEmpty, isDim } = {}) {
  const { vTheme } = vCtx
  const nSize = 10.5
  const nLead = 14
  const nSum = aCols.reduce((n, c) => n + c.w, 0)
  const aWide = aCols.map((c) => (c.w * 880) / nSum)
  const aOut = []
  let a
  let y
  const start = () => {
    a = vCtx.page(aOut.length ? `${sTitle} (cont.)` : sTitle, sSub)
    aOut.push(a)
    y = 92
    a.push(rect(40, y, 880, 26, vTheme.head, vTheme.headLine ? 0 : 4))
    let x = 40
    aCols.forEach((c, i) => {
      a.push(text(x + 8, y, aWide[i] - 12, 26, c.s, { size: 10, bold: true, color: vTheme.headInk }))
      x += aWide[i]
    })
    y += 26
    a.push(line(40, y, 920, y, vTheme.headLine ?? vTheme.line))
  }
  start()
  if (!aRows.length) a.push(text(48, y + 14, 860, 20, sEmpty, { size: 13, color: vTheme.muted }))
  aRows.forEach((v, n) => {
    const aCells = aCols.map((c, i) => {
      const vCell = c.cell(v, n + 1)
      if (vCell?.sPill !== undefined) return vCell
      const aParts = Array.isArray(vCell) ? vCell : [{ s: vCell }]
      return aParts.flatMap((p) => (p.s ? wrap(p.s, aWide[i] - 14, nSize, p.bold, 12).map((s) => ({ ...p, s })) : []))
    })
    const nHigh = Math.max(28, ...aCells.map((c) => (Array.isArray(c) ? c.length * nLead + 14 : 0)))
    if (y + nHigh > nBOTTOM) start()
    if (isDim?.(v)) a.push(rect(40, y, 880, nHigh, vTheme.none))
    let x = 40
    aCells.forEach((c, i) => {
      if (Array.isArray(c)) {
        // Baris berturut-turut dengan gaya sama menjadi satu kotak teks, supaya mudah diubah di PowerPoint
        for (let j = 0; j < c.length; ) {
          let k = j + 1
          while (k < c.length && c[k].bold === c[j].bold && c[k].muted === c[j].muted && c[k].color === c[j].color) k += 1
          a.push(para(x + 8, y + 7 + j * nLead, aWide[i] - 12, c.slice(j, k).map((p) => p.s), { size: nSize, lead: nLead, bold: Boolean(c[j].bold), color: c[j].color ?? (c[j].muted ? vTheme.muted : vTheme.ink) }))
          j = k
        }
      } else if (c.sPill) pill(a, vTheme, x + 8, y + 6, c.sPill, c.sColor, Math.min(pillWidth(c.sPill), aWide[i] - 10))
      x += aWide[i]
    })
    y += nHigh
    a.push(line(40, y, 920, y, vTheme.line))
  })
  return aOut
}
