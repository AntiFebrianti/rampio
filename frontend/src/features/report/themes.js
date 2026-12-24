// =========================
// 3 TEMPLATE LAPORAN. Yang berbeda hanya warna, sampul, bingkai halaman, dan penutup. Isi halamannya sama (periodSlides.js).
//   MODERN = navy dengan bentuk warna, garis fase di setiap halaman    PHOTO = sampul foto, judul biru, tabel biru    PLAIN = putih, hemat tinta
// Semua template bisa memakai foto sampul, foto penutup, dan latar halaman sendiri (Properties > Report). Kosong = desain bawaannya.
// =========================
import { circle, image, line, nH, nW, para, pie, rect, text, widthOf, wrap } from './canvas.js'

const sNAVY = '#101b38'
const vBASE = {
  ink: '#14213d', muted: '#5d6880', line: '#dfe4ee', soft: '#f4f6fb', accent: '#2f5bea', head: '#f4f6fb', headInk: '#5d6880', title: '#14213d',
  panel: sNAVY, panelInk: '#ffffff', panelMuted: '#a9b8de', panelTrack: '#2b3a63',
  done: '#17b890', now: '#2f5bea', bad: '#e5484d', warn: '#f2a33a', none: '#e1e6f1',
  aBars: [['#2f5bea', '#e2e9ff'], ['#17b890', '#d9f5ed'], ['#7a4fd0', '#ece4fb'], ['#f2a33a', '#ffeed3'], ['#0c7288', '#dbf0f4']],
  vPills: { green: ['#0b6f56', '#d9f5ed'], blue: ['#1f46c4', '#e2e9ff'], yellow: ['#8a5200', '#ffeed3'], red: ['#b3262b', '#ffe0e1'], purple: ['#5a35ad', '#ece4fb'], gray: ['#5d6880', '#eceff5'] },
}

// =========================
// ALAT BERSAMA
// =========================
// Logo dipaskan ke dalam kotak tanpa berubah bentuk. sSide: menempel ke kiri atau kanan. bChip: alas putih, supaya terbaca di latar gelap.
function logo(a, vPic, x, y, w, h, sSide, bChip) {
  if (!vPic) return 0
  const n = Math.min(w / vPic.Width, h / vPic.Height)
  const [nLw, nLh] = [vPic.Width * n, vPic.Height * n]
  const nPad = bChip ? 8 : 0
  const nX = sSide === 'right' ? x + w - nLw - nPad : x + nPad
  if (bChip) a.push(rect(nX - nPad, y - 6, nLw + 2 * nPad, h + 12, '#ffffff', 6))
  a.push(image(nX, y + (h - nLh) / 2, nLw, nLh, vPic.ImageId))
  return nLw + 2 * nPad
}
// Logo client lalu logo tim, rata kanan
function headLogos(a, vCtx) {
  const n = logo(a, vCtx.vImages.TEAM, 800, 26, 120, 28, 'right')
  logo(a, vCtx.vImages.CLIENT, 800 - (n ? n + 18 : 0), 26, 120, 28, 'right')
}
const cover = (a, vPic) => vPic && a.push(image(0, 0, nW, nH, vPic.ImageId))

// Foto di sampul Modern digelapkan dengan navy: paling gelap di kiri dan bawah, tempat tulisannya
const navyPhoto = (a, vPic) => {
  cover(a, vPic)
  a.push(rect(0, 0, nW, nH, sNAVY, 0, { alpha: 0.6 }), rect(0, 0, 600, nH, sNAVY, 0, { alpha: 0.72 }), rect(600, 420, nW - 600, nH - 420, sNAVY, 0, { alpha: 0.72 }))
}

// Garis fase: panjangnya menurut hari kerja, terisi menurut persennya, dengan titik di fase yang sedang berjalan
function ribbon(a, vCtx, x, y, w, h, { sTrack, sDone, sNow, sDot, sLabel, sLabelNow }) {
  const aPhases = vCtx.vData.Plan.Phases
  const nGap = aPhases.length > 20 ? 1 : 3
  const nUnit = (w - nGap * (aPhases.length - 1)) / aPhases.reduce((n, p) => n + Math.max(1, p.Days), 0)
  const iNow = aPhases.findIndex((p) => ['PROGRESS', 'LATE'].includes(p.Status))
  let nX = x
  let vDot
  aPhases.forEach((p, i) => {
    const nLong = Math.max(1, p.Days) * nUnit
    const nRound = Math.min(h / 2, nLong / 2)
    a.push(rect(nX, y, nLong, h, sTrack, nRound))
    const nDone = (nLong * p.Progress) / 100
    if (nDone >= 1) a.push(rect(nX, y, nDone, h, p.Progress >= 100 ? sDone : sNow, Math.min(nRound, nDone / 2)))
    if (i === iNow) vDot = nX + nDone
    if (sLabel && widthOf(p.Name, 9.5, i === iNow) + 4 <= nLong) a.push(text(nX, y + h + 4, nLong + 2, 16, p.Name, { size: 9.5, bold: i === iNow, color: i === iNow ? sLabelNow : sLabel }))
    nX += nLong + nGap
  })
  if (vDot === undefined) return
  a.push(circle(vDot, y + h / 2, h / 2 + 4, sLabel ? sLabelNow : sNow), circle(vDot, y + h / 2, h / 2 + 0.5, sDot))
  if (sLabel) a.push(text(Math.min(x + w - 90, Math.max(x, vDot - 45)), y - 22, 90, 14, 'WE ARE HERE', { size: 9, bold: true, color: sLabelNow, align: 'center' }))
}

const footText = (vCtx) => [vCtx.vProject.Name, vCtx.sTitle, 'Confidential'].join('  |  ')
const revText = (vCtx) => (vCtx.nRev ? `Revision ${vCtx.nRev}` : '')
// Kutipan rata kanan. Kosong = tidak tampil.
function quote(a, vCtx, x, y, w, vInk, sMark) {
  const { sQuote, sQuoteBy } = vCtx
  if (!sQuote.trim()) return
  const aLines = wrap(sQuote, w, 17, false, 5)
  a.push(rect(x + w - 40, y, 40, 34, sMark, 4))
  for (const n of [0, 11]) a.push(circle(x + w - 25 + n, y + 20, 4, '#ffffff'), pie(x + w - 21 + n, y + 20, 8, 0.75, 1, '#ffffff'))
  a.push(para(x, y + 48, w, aLines, { size: 17, lead: 24, color: vInk.ink, align: 'right' }))
  const nEnd = y + 48 + aLines.length * 24
  if (sQuoteBy.trim()) a.push(line(x + w - 220, nEnd + 14, x + w, nEnd + 14, vInk.line), text(x, nEnd + 24, w, 20, sQuoteBy, { size: 14, bold: true, color: vInk.ink, align: 'right' }))
}

// Seperempat lingkaran berwarna, tersusun seperti ubin 160 x 160
function tiles(a, x, y, aRows) {
  aRows.forEach((aRow, r) =>
    aRow.forEach((vTile, c) => {
      if (!vTile) return
      const [sBack, sFill, sCorner] = vTile
      const [nX, nY] = [x + c * 160, y + r * 160]
      a.push(rect(nX, nY, 160, 160, sBack))
      const [cx, cy, nFrom] = { TL: [nX, nY, 0.25], TR: [nX + 160, nY, 0.5], BR: [nX + 160, nY + 160, 0.75], BL: [nX, nY + 160, 0] }[sCorner]
      a.push(pie(cx, cy, 160, nFrom, nFrom + 0.25, sFill))
    }),
  )
}

// =========================
// MODERN
// =========================
const vDARK = { sTrack: '#2b3a63', sDone: vBASE.done, sNow: '#6d8dff', sDot: vBASE.accent, sLabel: '#a9b8de', sLabelNow: '#ffffff' }
const vMODERN = {
  ...vBASE,
  sColor: sNAVY,
  cover(vCtx) {
    const a = [rect(0, 0, nW, nH, sNAVY)]
    if (vCtx.vImages.COVER) navyPhoto(a, vCtx.vImages.COVER)
    else tiles(a, 640, 0, [[['#142145', '#2f5bea', 'BL'], ['#18264d', '#f2a33a', 'TL']], [['#18264d', '#17b890', 'TL'], ['#2f5bea', '#8ea6ff', 'BR']]])
    const n = logo(a, vCtx.vImages.CLIENT, 56, 48, 170, 34, 'left', true)
    logo(a, vCtx.vImages.TEAM, 56 + (n ? n + 14 : 0), 48, 170, 34, 'left', true)
    vCtx.sTitle.split(' ').forEach((s, i) => a.push(text(54, 132 + i * 60, 570, 66, s, { size: 62, bold: true, color: '#ffffff' })))
    const aName = wrap([vCtx.vProject.Name, vCtx.vData.Plan.Settings.Client].filter(Boolean).join('  -  '), 560, 19, false, 2)
    a.push(para(56, 270, 570, aName, { size: 19, lead: 25, color: '#c9d5ff' }))
    const y = 282 + aName.length * 25
    a.push(text(56, y, 560, 20, [vCtx.sDate, revText(vCtx)].filter(Boolean).join('  |  '), { size: 14, bold: true, color: '#ffffff' }))
    a.push(text(56, y + 22, 560, 18, vCtx.sPeriod, { size: 12, color: '#a9b8de' }))
    ribbon(a, vCtx, 56, 458, 848, 8, vDARK)
    return a
  },
  page(vCtx, sTitle, sSub, nPage) {
    const a = [rect(0, 0, nW, nH, '#ffffff')]
    cover(a, vCtx.vImages.PAGE)
    a.push(text(40, 24, 480, 34, sTitle, { size: 25, bold: true, color: vBASE.title }), text(40, 58, 560, 16, sSub, { size: 11, color: vBASE.muted }))
    headLogos(a, vCtx)
    ribbon(a, vCtx, 40, 508, 800, 5, { sTrack: vBASE.none, sDone: vBASE.done, sNow: vBASE.accent, sDot: '#ffffff' })
    a.push(text(40, 517, 700, 14, footText(vCtx), { size: 8.5, color: vBASE.muted }), text(860, 503, 60, 16, String(nPage), { size: 11, bold: true, color: vBASE.ink, align: 'right' }))
    return a
  },
  thanks(vCtx) {
    const a = [rect(0, 0, nW, nH, sNAVY)]
    if (vCtx.vImages.END) navyPhoto(a, vCtx.vImages.END)
    else tiles(a, 0, 380, [[['#18264d', '#17b890', 'TL'], ['#2f5bea', '#8ea6ff', 'BR'], ['#142145', '#f2a33a', 'BL']]])
    a.push(text(54, 60, 560, 76, 'Thank You', { size: 62, bold: true, color: '#ffffff' }))
    logo(a, vCtx.vImages.TEAM, 56, 176, 200, 44, 'left', true)
    quote(a, vCtx, 500, 250, 404, { ink: '#ffffff', line: '#5d74b8' }, '#2f5bea')
    return a
  },
}

// =========================
// PHOTO
// =========================
const sBLUE = '#0b5394'
const vPHOTO = {
  ...vBASE,
  title: '#2b5597', head: sBLUE, headInk: '#ffffff', accent: sBLUE, now: '#1d6fc4', done: '#2e8b3d', panel: '#f1f3f7', panelInk: '#14213d', panelMuted: '#5d6880', panelTrack: '#c9d0dc', soft: '#f1f3f7',
  sColor: sBLUE,
  cover(vCtx) {
    const a = [rect(0, 0, nW, nH, '#1c2430')]
    cover(a, vCtx.vImages.COVER)
    a.push(rect(0, 138, nW, nH - 138, '#0b0f17', 0, { alpha: 0.72 }), rect(0, 0, nW, 138, '#ffffff'))
    logo(a, vCtx.vImages.CLIENT, 56, 42, 280, 54, 'left')
    a.push(rect(66, 312, 5, 44, '#1fa3e0'))
    a.push(text(82, 312, 700, 24, [vCtx.sDate, revText(vCtx)].filter(Boolean).join('  |  '), { size: 18, bold: true, color: '#ffffff' }), text(82, 336, 700, 20, vCtx.sPeriod, { size: 13, color: '#dbe3ee' }))
    a.push(text(82, 376, 640, 54, vCtx.sTitle.toUpperCase(), { size: 42, bold: true, color: '#ffffff' }))
    a.push(para(82, 436, 600, wrap([vCtx.vProject.Name, vCtx.vData.Plan.Settings.Client].filter(Boolean).join('  -  '), 600, 18, true, 2), { size: 18, lead: 24, bold: true, color: '#ffffff' }))
    logo(a, vCtx.vImages.TEAM, 704, 444, 200, 44, 'right', true)
    return a
  },
  page(vCtx, sTitle, sSub, nPage) {
    const a = [rect(0, 0, nW, nH, '#ffffff')]
    cover(a, vCtx.vImages.PAGE)
    a.push(text(40, 22, 480, 34, sTitle.toUpperCase(), { size: 25, bold: true, color: '#2b5597' }), text(40, 57, 560, 16, sSub, { size: 11, color: vBASE.muted }))
    headLogos(a, vCtx)
    a.push(text(40, 512, 700, 14, footText(vCtx), { size: 8.5, color: vBASE.muted }), text(860, 511, 60, 16, String(nPage), { size: 11, bold: true, color: vBASE.ink, align: 'right' }))
    return a
  },
  thanks(vCtx) {
    const a = [rect(0, 0, nW, nH, '#1c2430')]
    cover(a, vCtx.vImages.END)
    a.push(rect(0, 0, nW, nH, '#0b0f17', 0, { alpha: 0.72 }), rect(0, 0, 455, nH, '#000000'))
    a.push(text(56, 56, 390, 70, 'Thank You', { size: 54, bold: true, color: '#ffffff' }))
    logo(a, vCtx.vImages.TEAM, 56, 446, 200, 44, 'left', true)
    quote(a, vCtx, 500, 264, 420, { ink: '#ffffff', line: '#4d9ad4' }, '#4f9ceb')
    return a
  },
}

// =========================
// PLAIN
// =========================
const vGRAY = Object.fromEntries(Object.entries(vBASE.vPills).map(([s, [sInk]]) => [s, [sInk, '#ffffff', sInk]]))
const vPLAIN = {
  ...vBASE,
  ink: '#1b1f27', title: '#1b1f27', head: '#ffffff', headInk: '#1b1f27', accent: '#1b1f27', soft: '#ffffff', panel: '#ffffff', panelInk: '#1b1f27', panelMuted: '#5d6470', panelTrack: '#d9dde4', panelLine: '#b9c0cc', headLine: '#1b1f27',
  now: '#4b5563', none: '#e5e7eb', vPills: vGRAY,
  sColor: '#4b5563',
  cover(vCtx) {
    const a = [rect(0, 0, nW, nH, '#ffffff')]
    const n = logo(a, vCtx.vImages.CLIENT, 56, 48, 180, 38, 'left')
    logo(a, vCtx.vImages.TEAM, 56 + (n ? n + 22 : 0), 48, 180, 38, 'left')
    a.push(line(56, 176, 904, 176, '#1b1f27', 2), text(54, 192, 800, 66, vCtx.sTitle, { size: 52, bold: true, color: '#1b1f27' }))
    const nWide = vCtx.vImages.COVER ? 420 : 800
    if (vCtx.vImages.COVER) a.push(image(508, 200, 396, 222.75, vCtx.vImages.COVER.ImageId))
    a.push(para(56, 268, nWide, wrap([vCtx.vProject.Name, vCtx.vData.Plan.Settings.Client].filter(Boolean).join('  -  '), nWide, 20, false, 2), { size: 20, lead: 26, color: '#1b1f27' }))
    a.push(text(56, 340, 800, 20, [vCtx.sDate, revText(vCtx)].filter(Boolean).join('  |  '), { size: 14, bold: true, color: '#1b1f27' }), text(56, 362, 800, 18, vCtx.sPeriod, { size: 12, color: '#5d6470' }))
    ribbon(a, vCtx, 56, 458, 848, 6, { sTrack: '#e5e7eb', sDone: '#4b5563', sNow: '#9aa3b2', sDot: '#ffffff', sLabel: '#5d6470', sLabelNow: '#1b1f27' })
    return a
  },
  page(vCtx, sTitle, sSub, nPage) {
    const a = [rect(0, 0, nW, nH, '#ffffff')]
    cover(a, vCtx.vImages.PAGE)
    a.push(text(40, 24, 480, 32, sTitle, { size: 22, bold: true, color: '#1b1f27' }), text(40, 55, 560, 16, sSub, { size: 11, color: '#5d6470' }))
    headLogos(a, vCtx)
    a.push(line(40, 80, 920, 80, '#1b1f27'), line(40, 504, 920, 504, '#d9dde4'), text(40, 512, 700, 14, footText(vCtx), { size: 8.5, color: '#5d6470' }), text(860, 511, 60, 16, String(nPage), { size: 11, bold: true, color: '#1b1f27', align: 'right' }))
    return a
  },
  thanks(vCtx) {
    const a = [rect(0, 0, nW, nH, '#ffffff'), text(54, 60, 600, 70, 'Thank You', { size: 52, bold: true, color: '#1b1f27' }), line(56, 140, 904, 140, '#1b1f27', 2)]
    if (vCtx.vImages.END) a.push(image(56, 172, 396, 222.75, vCtx.vImages.END.ImageId))
    logo(a, vCtx.vImages.TEAM, 56, 440, 200, 44, 'left')
    quote(a, vCtx, 484, 230, 420, { ink: '#1b1f27', line: '#b9c0cc' }, '#4b5563')
    return a
  },
}

export const vTEMPLATES = { MODERN: 'Modern', PHOTO: 'Photo', PLAIN: 'Plain' }
export const vTHEMES = { MODERN: vMODERN, PHOTO: vPHOTO, PLAIN: vPLAIN }
