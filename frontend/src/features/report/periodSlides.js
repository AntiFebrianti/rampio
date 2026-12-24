// =========================
// HALAMAN LAPORAN BERKALA. Semua judul dan nama field berbahasa Inggris, isinya sesuai yang diketik.
// Isi setiap halaman berada di x 40 sampai 920 dan y 92 sampai 490. Atas dan bawahnya milik template (themes.js).
// =========================
import { toDay, toIso, weekday, makeCalendar } from '../plan/workdays.js'
import { circle, line, para, pie, rect, text, widthOf, wrap } from './canvas.js'
import { dayMonth, longDate, periodText, rangeText, vTITLES } from './period.js'
import { autoRag, autoSummary, dueText, gapOf, gapText, reportRows, riskRows, vRAG, vSTATUS_TEXT } from './reportRows.js'
import { vTHEMES } from './themes.js'
import { timelineSlides } from './timelineSlides.js'

export const aPAGES = ['AGENDA', 'SUMMARY', 'ACTIVITIES', 'NEXT', 'TIMELINE', 'RISKS', 'OPEN', 'CALENDAR']
export const vPAGE_NAMES = { AGENDA: 'Agenda', SUMMARY: 'Project summary', ACTIVITIES: 'Activity progress', NEXT: 'What we do next', TIMELINE: 'Project timeline', RISKS: 'Risks and issues', OPEN: 'Open items', CALENDAR: 'Next four weeks' }
export const sQUOTE = 'Talent wins games, but teamwork and intelligence win championships'
export const sQUOTE_BY = 'Michael Jordan'

// Halaman awal untuk tiap jenis laporan. Bulanan dan tahunan yang ringkas hanya memuat kondisi, bukan daftar pekerjaan.
export function defaultPages(sType, sSize) {
  const aOff = sType === 'DAILY' ? ['AGENDA', 'TIMELINE', 'CALENDAR'] : ['MONTHLY', 'YEARLY'].includes(sType) ? (sSize === 'DETAIL' ? ['CALENDAR'] : ['AGENDA', 'ACTIVITIES', 'NEXT', 'OPEN', 'CALENDAR']) : []
  return aPAGES.filter((s) => !aOff.includes(s))
}
export const defaultOptions = (sType) => ({ Type: sType, Template: 'MODERN', Size: 'SUMMARY', Pages: null, Pic: false, Quote: sQUOTE, QuoteBy: sQUOTE_BY })

const vPILL = { DONE: 'green', PROGRESS: 'blue', LATE: 'red', UPCOMING: 'gray' }
const vRISK_PILL = { OPEN: 'yellow', 'IN PROGRESS': 'blue', MONITORED: 'purple', CLOSED: 'green' }
const vRISK_TEXT = { OPEN: 'Open', 'IN PROGRESS': 'In progress', MONITORED: 'Monitored', CLOSED: 'Closed' }
const vPRIORITY = { Critical: 'red', High: 'red', Medium: 'yellow', Low: 'gray' }
const vRAG_COLOR = { GREEN: 'done', YELLOW: 'warn', RED: 'bad' }
const nBOTTOM = 490

const pillWidth = (s, n = 9) => widthOf(s, n, true) + 16
function pill(a, vTheme, x, y, s, sColor, w = pillWidth(s)) {
  const [sInk, sBack, sLine] = vTheme.vPills[sColor]
  a.push(rect(x, y, w, 17, sBack, 8.5, sLine && { stroke: sLine }), text(x + 4, y, w - 8, 17, s, { size: 9, bold: true, color: sInk, align: 'center' }))
}

const dates = (v) => (!v.sStart ? 'To be confirmed' : v.sStart === v.sEnd ? dayMonth(v.sEnd) : `${dayMonth(v.sStart)} - ${dayMonth(v.sEnd)}`)

// =========================
// TABEL: teks panjang turun baris, dan halaman baru dibuat sendiri bila penuh
// aCols = [{ s, w, cell(baris, nomor) }]. cell -> teks, atau [{ s, bold?, muted?, color? }] untuk beberapa bagian, atau { sPill, sColor }
// =========================
function table(vCtx, sTitle, sSub, aCols, aRows, { sEmpty, isDim } = {}) {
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

// =========================
// HALAMAN
// =========================
function summary(vCtx) {
  const { vData, vContent, vTheme, vRows, sToday } = vCtx
  const { Plan, Before, BeforeDay } = vData
  const a = vCtx.page('Project summary', vCtx.sPeriod)

  // Panel kiri: persen, lampu, dan jumlah
  const nDone = Plan.Summary.Progress
  a.push(rect(40, 92, 250, 392, vTheme.panel, 10, vTheme.panelLine && { stroke: vTheme.panelLine }))
  a.push(circle(165, 187, 76, vTheme.panelTrack))
  if (nDone > 0) a.push(nDone >= 100 ? circle(165, 187, 76, vTheme.done) : pie(165, 187, 76, 0, nDone / 100, vTheme.done))
  a.push(circle(165, 187, 59, vTheme.panel), text(105, 166, 120, 38, `${nDone}%`, { size: 34, bold: true, color: vTheme.panelInk, align: 'center' }), text(105, 203, 120, 14, 'complete', { size: 11, color: vTheme.panelMuted, align: 'center' }))
  const sRag = vContent.Rag || autoRag(vData)
  a.push(circle(69, 294, 7, vTheme[vRAG_COLOR[sRag]]), text(84, 284, 196, 20, vRAG[sRag], { size: 15, bold: true, color: vTheme.panelInk }))
  const aWhy = wrap(vContent.Rag && vContent.RagReason ? vContent.RagReason : `${gapText(gapOf(vData))} (plan ${Plan.Summary.Planned}%)`, 210, 10.5, false, 3)
  if (Before !== null && aWhy.length < 3) aWhy.push(`${Before}% on ${dayMonth(BeforeDay)}`)
  a.push(para(62, 308, 216, aWhy, { size: 10.5, lead: 14, color: vTheme.panelMuted }))
  const { aRisks, aOpen } = riskRows(vData, false)
  const aStillOpen = aOpen.filter((v) => v.Status !== 'CLOSED')
  const nRisks = aRisks.filter((v) => v.Status !== 'CLOSED').length
  ;[[vRows.nLeft, vRows.nLeft === 1 ? 'task left' : 'tasks left', vTheme.panelInk], [aStillOpen.length, aStillOpen.length === 1 ? 'open item' : 'open items', aStillOpen.length ? vTheme.warn : vTheme.panelInk], [nRisks, nRisks === 1 ? 'risk or issue' : 'risks, issues', nRisks ? vTheme.bad : vTheme.panelInk]].forEach(([n, s, sColor], i) => {
    a.push(text(62 + i * 73, 368, 70, 30, String(n), { size: 25, bold: true, color: sColor }), text(62 + i * 73, 398, 72, 14, s, { size: 9.5, color: vTheme.panelMuted }))
  })
  const vMile = Plan.Summary.Milestone
  a.push(line(62, 424, 268, 424, vTheme.panelTrack), text(62, 432, 206, 14, vMile ? 'Next milestone' : 'Project end', { size: 10, color: vTheme.panelMuted }))
  a.push(para(62, 446, 214, wrap(vMile ? `${vMile.Name}, ${dayMonth(vMile.Date)}` : longDate(Plan.Settings.End), 212, 12, true, 2), { size: 12, lead: 15, bold: true, color: vTheme.panelInk }))

  // Ringkasan
  const aText = wrap(vContent.Summary ?? autoSummary(vData), 604, 12.5, false, 7)
  a.push(para(316, 94, 604, aText, { size: 12.5, lead: 17, color: vTheme.ink }))
  let y = 94 + aText.length * 17 + 12

  // Aktivitas utama: yang belum selesai lebih dulu bila tidak muat semua
  const bLong = ['MONTHLY', 'YEARLY'].includes(vData.Type)
  const aAll = bLong ? vRows.aPhases : [...vRows.aNow, ...vRows.aNext.filter((v) => !vRows.aNow.some((x) => x.sKey === v.sKey))]
  const nCards = aStillOpen.length ? 128 : 0
  const nFit = Math.max(1, Math.floor((484 - nCards - y - 48) / 26))
  const aPick = aAll.length > nFit ? new Set([...aAll.filter((v) => v.sStatus !== 'DONE'), ...aAll.filter((v) => v.sStatus === 'DONE').reverse()].slice(0, nFit)) : new Set(aAll)
  a.push(text(316, y, 400, 18, bLong ? 'Phases in this period' : 'Key activities', { size: 14, bold: true, color: vTheme.title }))
  if (aAll.length > nFit) a.push(text(620, y + 2, 300, 16, `${aAll.length - nFit} more`, { size: 10, color: vTheme.muted, align: 'right' }))
  y += 22
  a.push(rect(316, y, 604, 22, vTheme.head, vTheme.headLine ? 0 : 4))
  if (vTheme.headLine) a.push(line(316, y + 22, 920, y + 22, vTheme.headLine))
  for (const [x, s] of [[326, bLong ? 'Phase' : 'Activity'], [604, 'Due'], [672, 'Progress'], [822, 'Status']]) a.push(text(x, y, 200, 22, s, { size: 10, bold: true, color: vTheme.headInk }))
  y += 22
  if (!aAll.length) a.push(text(326, y + 6, 580, 18, 'No activities in this period', { size: 12, color: vTheme.muted }))
  for (const v of aAll.filter((x) => aPick.has(x))) {
    a.push(text(326, y, 270, 26, v.sName, { size: 11.5, bold: true, color: vTheme.ink }), text(604, y, 64, 26, v.sEnd ? dayMonth(v.sEnd) : '-', { size: 11, color: vTheme.ink }))
    if (v.nDone !== null) {
      a.push(rect(672, y + 10, 90, 7, vTheme.none, 3.5))
      if (v.nDone >= 3) a.push(rect(672, y + 10, 0.9 * v.nDone, 7, v.nDone >= 100 ? vTheme.done : vTheme.now, Math.min(3.5, 0.45 * v.nDone)))
      a.push(text(770, y, 44, 26, `${v.nDone}%`, { size: 10.5, color: vTheme.muted }))
    }
    pill(a, vTheme, 822, y + 5, vSTATUS_TEXT[v.sStatus], vPILL[v.sStatus], 90)
    y += 26
    a.push(line(316, y, 920, y, vTheme.line))
  }

  // Open item terdekat
  if (aStillOpen.length) {
    a.push(text(316, 360, 300, 18, 'Open items', { size: 14, bold: true, color: vTheme.title }))
    if (aStillOpen.length > 3) a.push(text(620, 362, 300, 16, `${aStillOpen.length - 3} more`, { size: 10, color: vTheme.muted, align: 'right' }))
    aStillOpen.slice(0, 3).forEach((v, i) => {
      const x = 316 + i * 204
      const sDue = dueText(v, sToday)
      a.push(rect(x, 382, 196, 102, '#ffffff', 8, { stroke: vTheme.line }), rect(x, 382, 4, 102, sDue === 'Overdue' ? vTheme.bad : sDue ? vTheme.warn : '#c4ccdc', 2))
      a.push(para(x + 16, 392, 172, wrap(v.Title, 170, 12, true, 2), { size: 12, lead: 16, bold: true, color: vTheme.ink }))
      if (v.AssignedParty) a.push(text(x + 16, 428, 172, 16, `From ${vCtx.party(v.AssignedParty)}`, { size: 10.5, color: vTheme.muted }))
      const sTag = sDue || (v.TargetDate ? `Due ${dayMonth(v.TargetDate)}` : vRISK_TEXT[v.Status])
      pill(a, vTheme, x + 16, 456, sTag, sDue === 'Overdue' ? 'red' : sDue ? 'yellow' : 'gray')
    })
  }
  return [a]
}

function activities(vCtx, sTitle, sSub, aRows, bAction) {
  const has = (s) => aRows.some((v) => v[s]?.trim())
  return table(vCtx, sTitle, sSub, [
    { s: 'No', w: 34, cell: (_, n) => String(n) },
    { s: 'Activity', w: 270, cell: (v) => [{ s: v.sName, bold: true }, { s: v.sPhase, muted: true }] },
    ...(vCtx.bPic ? [{ s: 'PIC', w: 100, cell: (v) => v.sPic }] : []),
    { s: 'Date', w: 116, cell: dates },
    { s: 'Status', w: 118, cell: (v) => ({ sPill: v.sStatus === 'PROGRESS' && v.nDone ? `${vSTATUS_TEXT.PROGRESS} ${v.nDone}%` : vSTATUS_TEXT[v.sStatus], sColor: vPILL[v.sStatus] }) },
    ...(has('sRemarks') ? [{ s: 'Remarks', w: 230, cell: (v) => v.sRemarks }] : []),
    ...(bAction && has('sAction') ? [{ s: 'Next action', w: 190, cell: (v) => v.sAction }] : []),
  ], aRows, { sEmpty: 'No activities in this period' })
}

const priority = (vTheme, v) => (v.Priority ? [{ s: v.Priority, bold: true, color: vTheme.vPills[vPRIORITY[v.Priority]][0] }] : '')
const riskStatus = (v) => ({ sPill: vRISK_TEXT[v.Status], sColor: vRISK_PILL[v.Status] })
const isClosed = (v) => v.Status === 'CLOSED'
const about = (v) => [{ s: v.Title, bold: true }, { s: v.Description, muted: true }]

// Kartu: tiga per halaman, lebih mudah dibaca dari jauh. Daftar panjang memakai tabel.
function riskCards(vCtx, aRows) {
  const { vTheme } = vCtx
  const aOut = []
  aRows.forEach((v, n) => {
    if (n % 3 === 0) aOut.push(vCtx.page(n ? 'Risks and issues (cont.)' : 'Risks and issues', 'What could delay the project, and how we resolve it'))
    const a = aOut.at(-1)
    const y = 92 + (n % 3) * 131
    const sColor = isClosed(v) ? '#c4ccdc' : { red: vTheme.bad, yellow: vTheme.warn }[vPRIORITY[v.Priority]] ?? '#c4ccdc'
    a.push(rect(40, y, 880, 121, '#ffffff', 10, { stroke: vTheme.line }), rect(40, y, 6, 121, sColor, 3))
    pill(a, vTheme, 64, y + 14, v.RiskType, v.RiskType === 'Issue' ? 'red' : 'yellow', 48)
    a.push(para(124, y + 12, 572, wrap(v.Title, 570, 14.5, true, 2), { size: 14.5, lead: 19, bold: true, color: vTheme.ink }))
    ;[['Impact', v.Impact || v.Description, 64, 300], ['How to resolve', v.Solution, 390, 306]].forEach(([s, sText, x, w]) => {
      if (sText) a.push(text(x, y + 54, w, 14, s, { size: 10, bold: true, color: vTheme.muted }), para(x, y + 69, w, wrap(sText, w - 4, 11, false, 2), { size: 11, lead: 14.5, color: vTheme.ink }))
    })
    a.push(text(64, y + 100, 620, 14, [v.AssignedParty && `Owner: ${vCtx.party(v.AssignedParty)}`, v.RaisedParty && `Raised by: ${vCtx.party(v.RaisedParty)}`, v.RaisedDate && `Raised: ${dayMonth(v.RaisedDate)}`].filter(Boolean).join('  |  '), { size: 10, color: vTheme.muted }))
    a.push(line(712, y + 14, 712, y + 107, vTheme.line))
    const sDue = dueText(v, vCtx.sToday)
    ;[['Priority', v.Priority || '-', v.Priority ? vTheme.vPills[vPRIORITY[v.Priority]][0] : vTheme.ink], ['Due date', v.TargetDate ? dayMonth(v.TargetDate) : '-', sDue === 'Overdue' ? vTheme.vPills.red[0] : vTheme.ink]].forEach(([s, sText, sInk], i) => {
      a.push(text(730, y + 14 + i * 30, 80, 20, s, { size: 10.5, color: vTheme.muted }), text(800, y + 14 + i * 30, 104, 20, sText, { size: 12.5, bold: true, color: sInk, align: 'right' }))
    })
    const vStatus = riskStatus(v)
    a.push(text(730, y + 76, 80, 20, 'Status', { size: 10.5, color: vTheme.muted }))
    pill(a, vTheme, 904 - pillWidth(vStatus.sPill), y + 77, vStatus.sPill, vStatus.sColor)
  })
  return aOut
}

function risks(vCtx, aRows) {
  const { vTheme, vContent } = vCtx
  if (aRows.length && vContent.Options.Template === 'MODERN' && vContent.Options.Size === 'SUMMARY') return riskCards(vCtx, aRows)
  const has = (s) => aRows.some((v) => v[s])
  return table(vCtx, 'Risks and issues', 'What could delay the project, and how we resolve it', [
    { s: 'Description', w: 190, cell: about },
    { s: 'Type', w: 54, cell: (v) => ({ sPill: v.RiskType, sColor: v.RiskType === 'Issue' ? 'red' : 'yellow' }) },
    { s: 'Owner', w: 64, cell: (v) => vCtx.party(v.AssignedParty) },
    { s: 'Raised by', w: 68, cell: (v) => vCtx.party(v.RaisedParty) },
    { s: 'Raised at', w: 60, cell: (v) => v.RaisedDate && dayMonth(v.RaisedDate) },
    { s: 'Due date', w: 60, cell: (v) => v.TargetDate && dayMonth(v.TargetDate) },
    { s: 'Priority', w: 58, cell: (v) => priority(vTheme, v) },
    ...(has('Impact') ? [{ s: 'Impact', w: 140, cell: (v) => v.Impact }] : []),
    ...(has('Solution') ? [{ s: 'How to resolve', w: 150, cell: (v) => v.Solution }] : []),
    { s: 'Status', w: 88, cell: riskStatus },
  ], aRows, { sEmpty: 'No risks or issues', isDim: isClosed })
}

function openItems(vCtx, aRows) {
  const has = (s) => aRows.some((v) => v[s])
  return table(vCtx, 'Open items', 'Data, access, decisions and approvals still pending', [
    { s: 'No', w: 34, cell: (_, n) => String(n) },
    { s: 'Item', w: 270, cell: about },
    { s: 'Priority', w: 66, cell: (v) => priority(vCtx.vTheme, v) },
    ...(has('Remarks') ? [{ s: 'Remarks', w: 210, cell: (v) => v.Remarks }] : []),
    { s: 'Raised at', w: 72, cell: (v) => v.RaisedDate && dayMonth(v.RaisedDate) },
    { s: 'Due date', w: 96, cell: (v) => (v.TargetDate ? [{ s: dayMonth(v.TargetDate) }, { s: dueText(v, vCtx.sToday), bold: true, color: vCtx.vTheme.vPills[dueText(v, vCtx.sToday) === 'Overdue' ? 'red' : 'yellow'][0] }] : '') },
    { s: 'Owner', w: 84, cell: (v) => vCtx.party(v.AssignedParty) },
    ...(vCtx.bPic && has('PicSolving') ? [{ s: 'PIC', w: 90, cell: (v) => v.PicSolving }] : []),
    { s: 'Status', w: 92, cell: riskStatus },
  ], aRows, { sEmpty: 'No open items', isDim: isClosed })
}

// Kalender empat minggu mulai dari minggu laporan. Satu warna untuk satu fase.
function calendar(vCtx) {
  const { vData, vTheme, sDay, nMeetingDay } = vCtx
  const { Plan, Type } = vData
  const vCal = makeCalendar(Plan.Settings)
  const nFirst = toDay(sDay) - weekday(toDay(sDay))
  const aDays = Plan.Settings.Workdays
  const a = vCtx.page('Next four weeks', rangeText(toIso(nFirst + aDays[0]), toIso(nFirst + 21 + aDays.at(-1))))
  const [nWide, nHigh] = [880 / aDays.length, 94]
  const aItems = Plan.Phases.flatMap((p, i) => (p.Activities.some((v) => v.Start) ? p.Activities.filter((v) => v.Start) : [p]).map((v) => ({ sName: v.Name, nFrom: toDay(v.Start), nTo: toDay(v.End), aColor: vTheme.aBars[i % vTheme.aBars.length] }))).sort((x, y) => x.nFrom - y.nFrom)
  aDays.forEach((n, c) => a.push(text(48 + c * nWide, 88, nWide, 18, ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][n], { size: 11, bold: true, color: vTheme.muted })))
  for (let w = 0; w < 4; w += 1) {
    const y = 108 + w * (nHigh + 2)
    const aRow = aDays.map((n) => nFirst + w * 7 + n)
    aRow.forEach((n, c) => {
      const vOff = vCal.holiday(n)
      const bToday = toIso(n) === sDay
      const x = 40 + c * nWide
      const vBox = vTheme.soft === '#ffffff' && { stroke: vTheme.line }
      a.push(rect(x + 1, y, nWide - 4, nHigh - 3, vOff ? '#fff1f1' : bToday ? '#e8eeff' : vTheme.soft, 6, vBox))
      const sIso = toIso(n)
      a.push(text(x + 10, y + 5, 60, 16, sIso.endsWith('-01') || (!w && !c) ? dayMonth(sIso) : String(Number(sIso.slice(8))), { size: 12, bold: true, color: vOff ? '#b3262b' : vTheme.ink }))
      if (vOff) a.push(para(x + 10, y + 28, nWide - 20, wrap(vOff[2] || 'Holiday', nWide - 22, 10.5, false, 3), { size: 10.5, lead: 14, color: '#b3262b' }))
      if (bToday) pill(a, vTheme, x + nWide - 62, y + 5, Type === 'WEEKLY' ? 'Meeting' : 'Today', 'blue', 52)
      else if (Type === 'WEEKLY' && aDays[c] === nMeetingDay && !vOff) a.push(text(x + nWide - 92, y + 5, 80, 16, 'Meeting', { size: 9.5, color: vTheme.muted, align: 'right' }))
    })
    // Batang dibagi di hari libur, dan paling banyak tiga lapis. Sisanya dihitung.
    const aLanes = [[], [], []]
    const aMore = aRow.map(() => 0)
    for (const v of aItems) {
      for (let c = 0; c < aRow.length; c += 1) {
        if (aRow[c] < v.nFrom || aRow[c] > v.nTo || vCal.holiday(aRow[c])) continue
        let d = c
        while (d + 1 < aRow.length && aRow[d + 1] <= v.nTo && !vCal.holiday(aRow[d + 1])) d += 1
        const aLane = aLanes.find((l) => !l.some(([p, q]) => p <= d && q >= c))
        if (aLane) {
          aLane.push([c, d])
          const nY = y + 25 + aLanes.indexOf(aLane) * 19
          const x = 40 + c * nWide + 6
          const nLong = (d - c + 1) * nWide - 16
          a.push(rect(x, nY, nLong, 17, v.aColor[1], 4), rect(x, nY, 3, 17, v.aColor[0], 1.5), text(x + 9, nY, nLong - 12, 17, v.sName, { size: 9.5, bold: true, color: vTheme.ink }))
        } else for (let i = c; i <= d; i += 1) aMore[i] += 1
        c = d
      }
    }
    aMore.forEach((n, c) => n && a.push(text(40 + c * nWide + 8, y + 80, nWide - 18, 11, `+${n} more`, { size: 8.5, color: vTheme.muted, align: 'right' })))
  }
  return [a]
}

function agenda(vCtx, aNames) {
  const { vTheme } = vCtx
  const a = vCtx.page('Agenda', vCtx.sPeriod)
  const nStep = Math.min(52, 370 / aNames.length)
  a.push(rect(112, 108, 5, nStep * aNames.length, vTheme.accent, 2.5))
  aNames.forEach((s, i) => a.push(text(52, 108 + i * nStep, 50, nStep, String(i + 1).padStart(2, '0'), { size: 20, bold: true, color: vTheme.accent }), text(140, 108 + i * nStep, 600, nStep, s, { size: 19, color: vTheme.ink })))
  return [a]
}

// =========================
// SEMUA HALAMAN. Hasil: [halaman], setiap halaman = daftar bentuk
// vImages = { TEAM, CLIENT, COVER_MODERN, END_MODERN, PAGE_MODERN, ... } dengan ukuran aslinya
// =========================
export function periodSlides({ vData, vContent, vProject, vImages, nMeetingDay, sNow, nRev }) {
  const { Options } = vContent
  const { Plan, Type, To } = vData
  const vTheme = vTHEMES[Options.Template]
  const sTeam = Plan.Team
  const sClient = Plan.Settings.ClientLabel || Plan.Settings.Client
  const sDay = Type === 'WEEKLY' ? toIso(toDay(To) + 1) : sNow // tanggal di sampul
  let nPage = 1
  const vCtx = {
    vData, vContent, vProject, vTheme, vImages: { TEAM: vImages.TEAM, CLIENT: vImages.CLIENT, COVER: vImages[`COVER_${Options.Template}`], END: vImages[`END_${Options.Template}`], PAGE: vImages[`PAGE_${Options.Template}`] }, nMeetingDay, nRev, sDay,
    sToday: Plan.Today, // jatuh tempo dihitung dari akhir periode
    sTitle: vTITLES[Type], sDate: longDate(sDay), sPeriod: periodText(vData, Plan.Settings.Start), bPic: Options.Pic,
    sQuote: Options.Quote, sQuoteBy: Options.QuoteBy,
    vRows: reportRows(vData, vContent),
    // Internal dan Client di Master ditulis dengan nama perusahaannya
    party: (s) => (s === 'Internal' && sTeam ? sTeam : s === 'Client' && sClient ? sClient : s),
    page: (sTitle, sSub) => vTheme.page(vCtx, sTitle, sSub, (nPage += 1)),
  }
  const bDetail = Options.Size === 'DETAIL'
  const aPages = aPAGES.filter((s) => (Options.Pages ?? defaultPages(Type, Options.Size)).includes(s))
  const { aRisks, aOpen } = riskRows(vData, bDetail)
  const vMake = {
    AGENDA: () => agenda(vCtx, aPages.filter((s) => s !== 'AGENDA').map((s) => vPAGE_NAMES[s])),
    SUMMARY: () => summary(vCtx),
    ACTIVITIES: () => activities(vCtx, 'Activity progress', vCtx.sPeriod, vCtx.vRows.aNow, true),
    NEXT: () => activities(vCtx, 'What we do next', `After ${longDate(To)}`, vCtx.vRows.aNext, false),
    TIMELINE: () => timelineSlides({ vPlan: Plan, vProject, bPercent: true, bDays: true, bDetail, bPic: Options.Pic, vFrame: { sColor: vTheme.sColor, page: (s, sSub, i) => vCtx.page(i ? `${s} (cont.)` : s, sSub) } }),
    RISKS: () => risks(vCtx, aRisks),
    OPEN: () => openItems(vCtx, aOpen),
    CALENDAR: () => calendar(vCtx),
  }
  return [vTheme.cover(vCtx), ...aPages.flatMap((s) => (s === 'AGENDA' && aPages.length < 2 ? [] : vMake[s]())), vTheme.thanks(vCtx)]
}

// TPI-CTH-Weekly Report-20261230-Rev1
export const reportName = ({ vData, vProject, sNow, nRev }) =>
  [vData.Plan.Team, vData.Plan.Settings.ClientLabel || vProject.Code, vTITLES[vData.Type], (vData.Type === 'WEEKLY' ? toIso(toDay(vData.To) + 1) : sNow).replaceAll('-', ''), nRev && `Rev${nRev}`].filter(Boolean).join('-').replace(/[^\w .-]/g, '')
