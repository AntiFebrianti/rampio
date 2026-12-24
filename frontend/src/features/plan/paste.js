// =========================
// MEMBACA TEMPELAN DARI EXCEL (atau MS Project) menjadi fase dan aktivitas.
// Hanya menebak: hasilnya selalu diperiksa dan bisa diubah user di PasteDialog sebelum disimpan.
// =========================
import { isDate, toDay, toIso } from './workdays.js'

// Isi satu sel bisa memuat Enter, dan Excel membungkusnya dengan tanda kutip
export function readCells(sText) {
  const aRows = [[]]
  let sCell = ''
  let bQuote = false
  const s = sText.replace(/\r\n?/g, '\n')
  for (let i = 0; i < s.length; i += 1) {
    const c = s[i]
    if (bQuote) {
      if (c !== '"') sCell += c
      else if (s[i + 1] === '"') {
        sCell += '"'
        i += 1
      } else bQuote = false
    } else if (c === '"' && !sCell && /^"(?:[^"]|"")*"(?=[\t\n]|$)/.test(s.slice(i))) bQuote = true
    else if (c === '\t' || c === '\n') {
      aRows.at(-1).push(sCell)
      sCell = ''
      if (c === '\n') aRows.push([])
    } else sCell += c
  }
  aRows.at(-1).push(sCell)
  return aRows.filter((a) => a.some((x) => x.trim()))
}

// ===== Kolom =====
export const aFIELDS = ['Name', 'Phase', 'Start', 'End', 'Pic', 'Progress', 'Status', 'Notes', 'Level']
const vHEADS = {
  Name: /^(activit(y|ies)|key activit(y|ies)|task|task name|tasks|name|nama|aktivitas|kegiatan|description|deskripsi|item|work item|pekerjaan|uraian|milestones?)$/,
  Phase: /^(phase|fase|stage|tahap|tahapan|bucket)$/,
  Start: /^((planned |plan |actual )?start( date)?|begin|from|(tanggal |tgl )?mulai|dari|date|tanggal|tgl)$/,
  End: /^((planned |plan )?(finish|end|due|target)( date)?|to|until|(tanggal |tgl )?selesai|sampai|deadline)$/,
  Pic: /^(pic|assigned to|assignee|owner|resource names?|resources?|person in charge|responsible|penanggung jawab)$/,
  Progress: /^(%|progress( ?\(?%\)?)?|% ?(complete|progress)|(percent|completion)( complete)?|kemajuan)$/,
  Status: /^status$/,
  Notes: /^(notes?|remarks?|keterangan|catatan|comments?)$/,
  Level: /^(no\.?|#|id|wbs|outline( number| level)?|level)$/,
}
const clean = (s) => (s ?? '').replace(/\s+/g, ' ').trim()
const aBLANK = ['', '?', '-', '–', '—', 'tbd', 'tba', 'n/a', 'na', 'nan']
const isBlank = (s) => aBLANK.includes(clean(s).toLowerCase())

// { bHead, vCols: { Name: 0, Start: 2, ... } }. Tanpa baris judul, kolom ditebak dari isinya.
export function findColumns(aCells) {
  let vBest = {}
  let nHead = -1
  aCells.slice(0, 10).forEach((aRow, n) => {
    const vCols = {}
    aRow.forEach((s, i) => {
      const sHead = clean(s).toLowerCase()
      const sField = aFIELDS.find((f) => !(f in vCols) && vHEADS[f].test(sHead))
      if (sField) vCols[sField] = i
    })
    // Judul lain untuk nama, misalnya "Phase / Activity": yang menyebut aktivitas, atau kolom pertama yang belum dikenali
    if (!('Name' in vCols) && !('Phase' in vCols && Object.keys(vCols).length < 2)) {
      const aLeft = aRow.map((s, i) => [clean(s).toLowerCase(), i]).filter(([s, i]) => s && !Object.values(vCols).includes(i))
      const vName = aLeft.find(([s]) => /activit|task|aktivitas|kegiatan|deliverable/.test(s)) ?? (!('Phase' in vCols) && Object.keys(vCols).length >= 2 && aLeft[0])
      if (vName) vCols.Name = vName[1]
    }
    // Satu kolom "Phase" tanpa nama aktivitas berarti kolom itulah namanya
    if (!('Name' in vCols) && 'Phase' in vCols) {
      vCols.Name = vCols.Phase
      delete vCols.Phase
    }
    if ('Name' in vCols && Object.keys(vCols).length > Math.max(1, Object.keys(vBest).length)) {
      vBest = vCols
      nHead = n
    }
  })
  if (nHead >= 0) return { nHead, vCols: vBest }

  const nWide = Math.max(...aCells.map((a) => a.length))
  const share = (i, fn) => {
    const a = aCells.map((r) => clean(r[i])).filter((s) => !isBlank(s))
    return a.length ? a.filter(fn).length / a.length : 0
  }
  const vCols = {}
  for (let i = 0; i < nWide; i += 1) {
    if (share(i, (s) => readDate(s, true, 2027) !== null) > 0.6) {
      if (!('Start' in vCols)) vCols.Start = i
      else if (!('End' in vCols)) vCols.End = i
    } else if (share(i, (s) => /^\d{1,3}\s*%$/.test(s)) > 0.6) vCols.Progress ??= i
    else if (share(i, (s) => /^\d+(\.\d+)*\.?$/.test(s)) > 0.6) vCols.Level ??= i
    else if (share(i, (s) => /[a-z]/i.test(s)) > 0.6) {
      if (!('Name' in vCols)) vCols.Name = i
      else vCols.Pic ??= i
    }
  }
  return { nHead: -1, vCols: { Name: 0, ...vCols } }
}

// ===== Tanggal =====
const aMONTHS = [/^jan/, /^(feb|peb)/, /^mar/, /^apr/, /^(may|mei)/, /^jun/, /^jul/, /^(aug|agu|ags)/, /^sep/, /^(oct|okt)/, /^(nov|nop)/, /^(dec|des)/]
const vNUM = /^(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?$/
const bare = (s) => clean(s).replace(/^[a-z']+,?\s+(?=\d)/i, '').replace(/\s+\d{1,2}[:.]\d{2}(:\d{2})?(\s*[ap]m)?$/i, '')
const year = (s, nYear) => (s ? (s.length <= 2 ? 2000 + Number(s) : Number(s)) : nYear)

function make(y, m, d) {
  const s = `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`
  return isDate(s) && m >= 1 && m <= 12 && d >= 1 && toIso(toDay(s)) === s ? s : null
}

// 2027-01-04, atau null bila tidak terbaca. bDayFirst: 04/01 = 4 Januari.
export function readDate(sText, bDayFirst, nYear) {
  const s = bare(sText)
  let m = /^(\d{4})[/.-](\d{1,2})[/.-](\d{1,2})/.exec(s)
  if (m) return make(Number(m[1]), Number(m[2]), Number(m[3]))
  m = vNUM.exec(s)
  if (m) return make(year(m[3], nYear), Number(m[bDayFirst ? 2 : 1]), Number(m[bDayFirst ? 1 : 2]))
  m = /^(\d{1,2})[\s-]*([a-z]{3,})\.?[\s,'-]*(\d{4}|\d{2})?$/i.exec(s)
  const m2 = !m && /^([a-z]{3,})\.?[\s-]*(\d{1,2})(?:st|nd|rd|th)?(?:[\s,'-]+(\d{4}|\d{2}))?$/i.exec(clean(sText).replace(/^[a-z]+,\s*/i, ''))
  const [sDay, sMonth, sYear] = m ? [m[1], m[2], m[3]] : m2 ? [m2[2], m2[1], m2[3]] : []
  if (sMonth) {
    const nMonth = aMONTHS.findIndex((v) => v.test(sMonth.toLowerCase())) + 1
    return nMonth ? make(year(sYear, nYear), nMonth, Number(sDay)) : null
  }
  if (/^[34567]\d{4}$/.test(s)) return toIso(Number(s) - 25569) // nomor hari Excel, bila selnya tidak berformat tanggal
  return null
}

// Urutan hari dan bulan pada 04/01/2027: { bNumeric, bSure, bDayFirst }
export function dateOrder(aCells, vCols) {
  const aAll = aCells.flatMap((r) => [r[vCols.Start], r[vCols.End]]).flatMap((s) => (s ? clean(s).split(/\s+(?:-|–|to|s\/d)\s+/) : [])).map((s) => vNUM.exec(bare(s))).filter(Boolean)
  const bDay = aAll.some((m) => Number(m[1]) > 12)
  const bMonth = aAll.some((m) => Number(m[2]) > 12)
  return { bNumeric: aAll.length > 0, bSure: bDay !== bMonth, bDayFirst: bDay || !bMonth }
}

// ===== Isi baris =====
const reDOC = /[\u{1F4C3}\u{1F4C4}\u{1F4C4}\u{1F4DD}\u{1F4D1}\u{1F4CB}\u{1F5CE}\u{1F5CF}]\uFE0F?/gu
const reSIGN = /[\u{270D}\u{1F58A}\u{1F58B}\u{1F58C}\u{2712}]\uFE0F?/gu
const reMILE = /\b(milestone|go[- ]?live|kick[- ]?off|cut[- ]?over)\b/i

function progressOf(sProgress, sStatus, bFraction) {
  if (!isBlank(sProgress)) {
    const n = Number(clean(sProgress).replace(/\s*%$/, '').replace(',', '.'))
    if (Number.isFinite(n)) return Math.min(100, Math.max(0, Math.round(bFraction && !/%/.test(sProgress) ? n * 100 : n)))
  }
  const s = clean(sStatus).toLowerCase()
  if (/^(not|belum|un|in ?complete)/.test(s)) return 0
  if (/(progress|ongoing|on going|berjalan|proses|wip|started)/.test(s)) return 50
  return /(done|complete|finish|selesai|closed|100)/.test(s) ? 100 : 0
}

// Baris siap diperiksa: { nKey, sType: PHASE | ACT | MILE | SKIP, Name, Start, End, Pic, Notes, Progress, Doc, Sign, sBad }
export function readRows(aCells, { nHead, vCols }, bDayFirst, sFrom) {
  const nYear = Number(sFrom.slice(0, 4))
  const get = (r, sField) => (vCols[sField] >= 0 ? (r[vCols[sField]] ?? '') : '')
  const aBody = aCells.slice(nHead + 1).filter((r) => clean(get(r, 'Name')) || clean(get(r, 'Phase')))
  const aNums = aBody.map((r) => clean(get(r, 'Progress'))).filter((s) => !isBlank(s) && !s.includes('%')).map((s) => Number(s.replace(',', '.')))
  const bFraction = aNums.length > 0 && aNums.every((n) => n <= 1) // Excel menyimpan 75% sebagai 0,75

  // Tanpa tahun: tahun mulai project, atau tahun berikutnya bila jatuhnya jauh sebelum project mulai
  const date = (s) => {
    const sDay = readDate(s, bDayFirst, nYear)
    const bNoYear = sDay && readDate(s, bDayFirst, nYear + 1) !== sDay
    return bNoYear && toDay(sDay) < toDay(sFrom) - 120 ? readDate(s, bDayFirst, nYear + 1) : sDay
  }

  const aRows = []
  let sGroup = null
  aBody.forEach((r) => {
    const sPhase = clean(get(r, 'Phase'))
    if (sPhase && sPhase !== sGroup) {
      sGroup = sPhase
      aRows.push({ bPhase: true, sRaw: sPhase, Start: '', End: '', Pic: '', Notes: '', Progress: 0, sLevel: '', nIndent: 0 })
    }
    const sRaw = get(r, 'Name')
    if (!clean(sRaw)) return
    let [sStart, sEnd] = [get(r, 'Start'), get(r, 'End')]
    const aSpan = clean(sStart).split(/\s+(?:-|–|to|s\/d)\s+/)
    if (aSpan.length === 2 && isBlank(sEnd)) [sStart, sEnd] = aSpan // "4 Jan - 8 Jan" dalam satu kolom
    const Start = isBlank(sStart) ? '' : date(sStart)
    const End = isBlank(sEnd) ? '' : date(sEnd)
    aRows.push({
      sRaw, nIndent: /^[\s\u00a0]*/.exec(sRaw)[0].length, sLevel: clean(get(r, 'Level')).replace(/\.$/, ''),
      Start: Start || End || '', End: End || Start || '',
      sBad: Start === null ? clean(sStart) : End === null ? clean(sEnd) : Start && End && End < Start ? 'ORDER' : '',
      Pic: isBlank(get(r, 'Pic')) ? '' : clean(get(r, 'Pic')).replace(/\s*[;/&\n]\s*/g, ', '), Notes: get(r, 'Notes').trim().slice(0, 2000),
      Progress: progressOf(get(r, 'Progress'), get(r, 'Status'), bFraction),
      bOnlyName: ['Start', 'End', 'Pic', 'Progress', 'Status'].every((f) => !clean(get(r, f))),
    })
  })
  markPhases(aRows)
  return aRows.map((v, nKey) => {
    const Doc = v.sRaw.search(reDOC) >= 0
    const Sign = v.sRaw.search(reSIGN) >= 0
    const sFull = clean(v.sRaw.replace(reDOC, '').replace(reSIGN, '').replace(/^[\s\u00a0•▪◦*-]+/, '').replace(/\*+\s*$/, ''))
    const bBad = v.sBad === 'ORDER'
    return {
      nKey, Name: sFull.slice(0, 100), Start: v.Start, End: bBad ? v.Start : v.End, sBad: v.sBad ?? '', Pic: v.Pic,
      Notes: sFull.length > 100 ? `${sFull}\n${v.Notes}`.trim().slice(0, 2000) : v.Notes, Progress: v.Progress, Doc, Sign,
      sType: v.bSkip || !sFull ? 'SKIP' : v.bPhase ? 'PHASE' : v.Start === v.End && reMILE.test(sFull) ? 'MILE' : 'ACT',
    }
  })
}

// Mana yang fase: kolom Phase, nomor bertingkat, spasi di depan, baris yang hanya berisi nama, atau HURUF BESAR SEMUA
function markPhases(aRows) {
  if (aRows.some((v) => v.bPhase)) return
  const byDepth = (fnDepth) => {
    const aDepth = aRows.map(fnDepth)
    let nTop = Math.min(...aDepth)
    if (Math.max(...aDepth) === nTop) return false
    // Hanya satu baris paling atas dengan dua tingkat di bawahnya: itu nama project-nya
    if (aDepth.filter((n) => n === nTop).length === 1 && aDepth[0] === nTop && new Set(aDepth).size > 2) {
      aRows[0].bSkip = true
      nTop = Math.min(...aDepth.slice(1))
    }
    aRows.forEach((v, i) => (v.bPhase = !v.bSkip && aDepth[i] === nTop))
    return true
  }
  if (aRows.every((v) => /^\d+(\.\d+)*$/.test(v.sLevel)) && aRows.some((v) => v.sLevel.includes('.')) && byDepth((v) => v.sLevel.split('.').length)) return
  if (byDepth((v) => v.nIndent)) return
  const isCaps = (v) => /[A-Z]{2}/.test(v.sRaw) && v.sRaw === v.sRaw.toUpperCase()
  for (const fn of [(v) => v.bOnlyName, isCaps]) {
    const n = aRows.filter(fn).length
    if (n && n < aRows.length && fn(aRows[0])) {
      aRows.forEach((v) => (v.bPhase = fn(v)))
      return
    }
  }
}

// Baris yang sudah diperiksa menjadi kiriman ke server. sFirst: fase untuk baris sebelum fase pertama.
export function toPhases(aRows, sFirst, sFrom, aHave) {
  const aOut = []
  let vPhase = null
  const open = (sName, v) => {
    vPhase = aOut.find((p) => p.name.toLowerCase() === sName.toLowerCase())
    if (!vPhase) aOut.push((vPhase = { name: sName, start: v?.Start ?? '', end: v?.End ?? '', progress: v?.Progress ?? 0, activities: [] }))
  }
  for (const v of aRows) {
    if (v.sType === 'SKIP') continue
    if (v.sType === 'PHASE') {
      open(v.Name, v)
      continue
    }
    if (!vPhase) {
      if (!sFirst) return { aPhases: [], bNoPhase: true }
      open(sFirst)
    }
    // Nama yang sama dua kali di satu fase diberi nomor, supaya tidak ada yang hilang
    let sName = v.Name
    for (let n = 2; vPhase.activities.some((a) => a.name.toLowerCase() === sName.toLowerCase()); n += 1) sName = `${v.Name.slice(0, 94)} (${n})`
    vPhase.activities.push({ name: sName, pic: v.Pic, notes: v.Notes, start: v.Start || null, end: v.End || null, milestone: v.sType === 'MILE', doc: v.Doc, sign: v.Sign, progress: v.Progress })
  }
  // Fase harus bertanggal: dari aktivitasnya, atau menyambung fase sebelumnya
  let sNext = sFrom
  for (const p of aOut) {
    const vOld = aHave.find((x) => x.Name.toLowerCase() === p.name.toLowerCase())
    p.bHave = Boolean(vOld)
    const aDays = p.activities.filter((a) => a.start).flatMap((a) => [a.start, a.end]).sort()
    if (vOld) [p.start, p.end] = [vOld.Start, vOld.End]
    else if (!p.start) {
      p.bGuess = !aDays.length
      p.start = aDays[0] ?? sNext
      p.end = aDays.at(-1) ?? sNext
    }
    sNext = p.end
  }
  return { aPhases: aOut, bNoPhase: false }
}
