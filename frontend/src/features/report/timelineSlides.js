// =========================
// REPORT TIMELINE: judul, durasi, persen, lalu fase dengan batang waktunya. Untuk ditunjukkan ke client, jadi
// catatan internal (siapa yang mengonfirmasi, berapa yang belum PASSED) tidak pernah ikut. Aktivitas hanya di Detail, PIC hanya bila diminta.
// =========================
import { contrast } from '../projects/color.js'
import { shortDate, toDay, toIso, weekday } from '../plan/workdays.js'
import { sREPORT_LANG as sLang, te as t } from './english.js'
import { diamond, line, nW, rect, text, tint, vINK, vSTATUS, widthOf } from './canvas.js'

const nHEAD = 40
const nMAX_ROW = 30
const nROWS = 16 // baris per halaman

// Fase beserta judul kelompoknya, dalam urutan yang sama dengan halaman Timeline
export function rowsOf(vPlan, bDetail, bPic) {
  const aOut = []
  vPlan.Phases.forEach((p, i) => {
    if (p.Group && p.Group !== vPlan.Phases[i - 1]?.Group) aOut.push({ ...vPlan.Groups.find((g) => g.Name === p.Group), bGroup: true })
    aOut.push({ Name: p.Name, Start: p.Start, End: p.End, Days: p.Days, Progress: p.Progress, Status: p.Status, nIn: p.Group ? 1 : 0, bPhase: true })
    if (bDetail) for (const v of p.Activities) aOut.push({ Name: bPic && v.Pic ? `${v.Name} (${v.Pic})` : v.Name, Start: v.Start, End: v.End, Days: v.Milestone ? '' : v.Days || '', Progress: v.Progress, Status: v.Status, nIn: p.Group ? 2 : 1, bMile: v.Milestone, bAct: true })
  })
  return aOut
}

// Satu halaman bila muat. Judul kelompok dan fase tidak pernah tertinggal sendirian di bawah halaman.
// Aktivitas yang berlanjut ke halaman berikutnya didahului nama fasenya lagi.
export function pagesOf(aRows) {
  const aOut = []
  for (let i = 0; i < aRows.length; ) {
    const vPhase = aRows[i].bAct ? aRows.slice(0, i).findLast((v) => v.bPhase) : null
    let n = Math.min(nROWS - (vPhase ? 1 : 0), aRows.length - i)
    while (n > 1 && i + n < aRows.length && !aRows[i + n - 1].bAct && (aRows[i + n - 1].bGroup || aRows[i + n].bAct)) n -= 1
    aOut.push([...(vPhase ? [{ ...vPhase, Name: `${vPhase.Name} (cont.)` }] : []), ...aRows.slice(i, i + n)])
    i += n
  }
  return aOut
}

// vFrame = bingkai halaman laporan berkala: { page(judul, keterangan) -> halaman baru, sColor }. Kosong = halaman sendiri dengan ringkasan di atasnya.
export function timelineSlides({ vPlan, vProject, bPercent, bDays, bDetail, bPic, vFrame }) {
  const nPAD = vFrame ? 40 : 36
  const nTOP = vFrame ? 92 : 132 // atas tabel
  const nBOTTOM = vFrame ? 438 : 492
  const nLEGEND = vFrame ? 479 : 513
  const { Settings, Summary, Today } = vPlan
  const aPages = pagesOf(rowsOf(vPlan, bDetail, bPic))
  const sColor = vFrame?.sColor ?? vProject.Color
  const sOnColor = contrast(sColor, '#ffffff') >= contrast(sColor, '#000000') ? '#ffffff' : '#000000'
  const day = (s, bYear = true) => shortDate(s, sLang, bYear).replace('Sept', 'Sep')

  // Kolom kiri menyesuaikan pilihan
  const nName = bDetail ? 236 : 196
  const nDate = 128
  const nDayW = bDays ? 40 : 0
  const nPct = bPercent ? 44 : 0
  const nLeft = nPAD + nName + nDate + nDayW + nPct + 12
  const nRight = nW - nPAD

  // Skala waktu: dari Senin pertama sampai Minggu terakhir
  const aAll = [Settings, ...vPlan.Phases, ...(bDetail ? vPlan.Phases.flatMap((p) => p.Activities.filter((v) => v.Start)) : [])]
  const nMin = Math.min(...aAll.map((v) => toDay(v.Start)))
  const nMax = Math.max(...aAll.map((v) => toDay(v.End)))
  const nFrom = nMin - weekday(nMin)
  const nTo = nMax + 6 - weekday(nMax)
  const nPx = (nRight - nLeft) / (nTo - nFrom + 1)
  const at = (n) => nLeft + (n - nFrom) * nPx
  const months = () => {
    const aOut = []
    for (let n = nFrom; n <= nTo; ) {
      const [y, m] = toIso(n).split('-').map(Number)
      const nNext = Math.min(nTo + 1, Math.round(Date.UTC(y, m, 1) / 86_400_000))
      aOut.push([n, nNext, y, m])
      n = nNext
    }
    return aOut
  }

  return aPages.map((aRows, iPage) => {
    const a = vFrame ? vFrame.page('Project timeline', `As of ${day(Today)}`, iPage) : [rect(0, 0, nW, 6, sColor)]
    const nRow = Math.min(nMAX_ROW, (nBOTTOM - nTOP - nHEAD) / (aPages.length > 1 ? nROWS : aRows.length)) // ukuran huruf sama di semua halaman
    const nEnd = nTOP + nHEAD + nRow * aRows.length
    const nSize = Math.min(12, nRow * 0.5)

    // Judul
    if (!vFrame) a.push(text(nPAD, 20, 560, 30, 'Project Timeline', { size: 24, bold: true }))
    if (!vFrame) a.push(text(nPAD, 50, 560, 18, [vProject.Name, Settings.Client].filter(Boolean).join('  -  '), { size: 13, color: vINK.muted }))
    if (!vFrame) a.push(text(nRight - 300, 22, 300, 16, t('asOf', { date: day(Today) }), { size: 11, color: vINK.muted, align: 'right' }))
    if (!vFrame && aPages.length > 1) a.push(text(nRight - 300, 38, 300, 16, `${iPage + 1} / ${aPages.length}`, { size: 11, color: vINK.muted, align: 'right' }))

    // Ringkasan
    const aFacts = vFrame ? [] : [
      [t('duration'), `${day(Settings.Start)} - ${day(Settings.End)}`],
      [t('currentPhase'), Summary.Current.join(', ') || (Summary.Progress >= 100 ? t('allDone') : '-')],
      ...(bPercent ? [['Progress', `${Summary.Progress}%`]] : []),
    ]
    const nCard = (nRight - nPAD - 10 * (aFacts.length - 1)) / aFacts.length
    aFacts.forEach(([sLabel, sValue], i) => {
      const x = nPAD + i * (nCard + 10)
      a.push(rect(x, 78, nCard, 42, vINK.soft, 6), text(x + 12, 82, nCard - 24, 14, sLabel, { size: 10, color: vINK.muted }), text(x + 12, 97, nCard - 24, 18, sValue, { size: 13, bold: true }))
    })

    // Kepala tabel
    a.push(rect(nPAD, nTOP, nRight - nPAD, nHEAD, sColor))
    const vHead = { size: 11, bold: true, color: sOnColor }
    a.push(text(nPAD + 8, nTOP, nName - 12, nHEAD, t('phase'), vHead), text(nPAD + nName, nTOP, nDate, nHEAD, t('date'), vHead))
    if (bDays) a.push(text(nPAD + nName + nDate, nTOP, nDayW, nHEAD, t('daysShort'), { ...vHead, align: 'center' }))
    if (bPercent) a.push(text(nPAD + nName + nDate + nDayW, nTOP, nPct, nHEAD, '%', { ...vHead, align: 'center' }))
    for (const [n, nNext, y, m] of months()) {
      const nLong = (nNext - n) * nPx
      const vDate = new Date(Date.UTC(y, m - 1, 1))
      const name = (vOpt) => vDate.toLocaleDateString('en-GB', { ...vOpt, timeZone: 'UTC' })
      const sFull = name({ month: 'short', year: 'numeric' })
      const sShort = name({ month: 'short' })
      const s = [sFull, sShort].find((x) => widthOf(x, 10, true) + 6 <= nLong)
      if (s) a.push(text(at(n) + 4, nTOP, nLong - 4, nHEAD / 2, s, { size: 10, bold: true, color: sOnColor }))
      if (n > nFrom) a.push(line(at(n), nTOP, at(n), nEnd, vINK.line, 0.75))
    }
    // Tanggal setiap Senin, dijarangkan bila sempit
    const nStep = Math.max(1, Math.ceil(17 / (7 * nPx)))
    for (let n = nFrom, i = 0; n <= nTo; n += 7, i += 1) if (i % nStep === 0) a.push(text(at(n) + 4, nTOP + nHEAD / 2, 7 * nPx * nStep - 4, nHEAD / 2, String(Number(toIso(n).slice(8))), { size: 8, color: sOnColor }))

    aRows.forEach((v, i) => {
      const y = nTOP + nHEAD + i * nRow
      if (v.bGroup) a.push(rect(nPAD, y, nRight - nPAD, nRow, tint(sColor, 0.12)))
      a.push(line(nPAD, y + nRow, nRight, y + nRow, vINK.line, 0.75))
      const nIn = v.nIn ? v.nIn * 14 : 0
      a.push(text(nPAD + 8 + nIn, y, nName - 14 - nIn, nRow, v.Name, { size: nSize, bold: v.bGroup || (bDetail ? v.bPhase : !v.nIn), color: v.bAct ? vINK.muted : vINK.ink }))
      a.push(text(nPAD + nName, y, nDate, nRow, !v.Start ? t('dateLater') : v.bMile || v.Start === v.End ? day(v.Start) : `${day(v.Start, false)} - ${day(v.End)}`, { size: nSize - 1.5, color: vINK.muted }))
      if (bDays && !v.bGroup) a.push(text(nPAD + nName + nDate, y, nDayW, nRow, v.Days, { size: nSize - 1, align: 'center' }))
      if (bPercent && !v.bMile) a.push(text(nPAD + nName + nDate + nDayW, y, nPct, nRow, `${v.Progress}%`, { size: nSize - 1, bold: !v.bAct, align: 'center' }))
      if (!v.Start) return
      const nThick = v.bGroup ? Math.min(6, nRow * 0.25) : Math.min(14, nRow * (v.bAct ? 0.32 : 0.5))
      const nX = at(toDay(v.Start))
      if (v.bMile) {
        const n = Math.min(12, nRow * 0.5)
        a.push(diamond(nX + nPx / 2 - n / 2, y + (nRow - n) / 2, n, n, vSTATUS[v.Status]))
        return
      }
      const nLong = Math.max(3, at(toDay(v.End) + 1) - nX)
      const nY = y + (nRow - nThick) / 2
      const nRound = Math.min(3, nLong / 2)
      a.push(rect(nX, nY, nLong, nThick, tint(vSTATUS[v.Status], bPercent ? 0.35 : 1), nRound))
      if (bPercent && v.Progress > 0) a.push(rect(nX, nY, Math.max(2, (nLong * v.Progress) / 100), nThick, vSTATUS[v.Status], Math.min(nRound, (nLong * v.Progress) / 200)))
    })

    // Hari ini dan selesai project
    let vBefore = null // label pertama, supaya yang kedua turun satu baris bila bertumpuk
    const mark = (nX, sColorM, s, bLeft) => {
      const w = widthOf(s, 9, true) + 10
      const x = Math.min(nRight - w, Math.max(nLeft, bLeft ? nX - w : nX))
      const y = nEnd + (vBefore && x < vBefore[1] + 2 && x + w > vBefore[0] - 2 ? 21 : 4)
      vBefore = [x, x + w]
      a.push(line(nX, nTOP + nHEAD, nX, y, sColorM, 1.5), rect(x, y, w, 15, sColorM, 2), text(x, y, w, 15, s, { size: 9, bold: true, color: '#ffffff', align: 'center' }))
    }
    const nToday = toDay(Today)
    const nLast = toDay(Settings.End)
    if (nToday >= nFrom && nToday <= nTo) mark(at(nToday) + nPx / 2, '#c42121', `${t('today')} ${day(Today, false)}`, nToday <= nLast)
    mark(at(nLast + 1), vINK.ink, `${t('projectEnd')} ${day(Settings.End, false)}`, nToday > nLast)

    // Keterangan warna, hanya yang dipakai
    let x = nPAD
    for (const s of Object.keys(vSTATUS).filter((k) => aPages.flat().some((v) => v.Status === k))) {
      const sText = t(`plan${s}`)
      const w = widthOf(sText, 10, false)
      a.push(rect(x, nLEGEND + 4, 12, 8, vSTATUS[s], 2), text(x + 17, nLEGEND, w + 4, 16, sText, { size: 10, color: vINK.muted }))
      x += w + 38
    }
    return a
  })
}
