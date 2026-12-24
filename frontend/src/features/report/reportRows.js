// =========================
// ISI LAPORAN dari Timeline dan Risk & Issue: aktivitas periode ini, pekerjaan berikutnya, lampu status, dan ringkasan awal.
// Fase yang persennya dari log testing tampil dengan persennya, lalu aktivitas di dalamnya sebagai jadwal: tanpa persen, dan tidak pernah disebut terlambat.
// =========================
import { toDay } from '../plan/workdays.js'
import { sOPEN_ITEM } from '../records/riskFields.js'

const vAHEAD = { DAILY: 7, WEEKLY: 14, MONTHLY: 31, YEARLY: 90, CUSTOM: 14 } // sejauh apa "pekerjaan berikutnya" dilihat, dalam hari
export const vSTATUS_TEXT = { DONE: 'Completed', PROGRESS: 'In progress', LATE: 'Late', UPCOMING: 'Not started' }

export function itemsOf(vPlan) {
  return vPlan.Phases.flatMap((p) => {
    const bActs = p.Mode === 'ACTS'
    const status = (v) => (bActs ? v.Status : v.Progress >= 100 || p.Status === 'DONE' ? 'DONE' : v.Start && v.Start <= vPlan.Today ? 'PROGRESS' : 'UPCOMING')
    const aActs = p.Activities.map((v) => ({ sKey: `${p.PhaseId}-${v.ActId}`, sPhase: p.Name, sName: v.Name, sPic: v.Pic, sStart: v.Start, sEnd: v.End, nDone: v.Milestone || !bActs ? null : v.Progress, sStatus: status(v), bTask: true }))
    return bActs ? aActs : [{ ...phaseItem(p), bTask: !aActs.length }, ...aActs]
  })
}
const phaseItem = (p) => ({ sKey: String(p.PhaseId), sPhase: p.Group, sName: p.Name, sPic: '', sStart: p.Start, sEnd: p.End, nDone: p.Progress, sStatus: p.Status })

// Tanggal yang sama: fase dulu, baru aktivitas di dalamnya
const byDate = (a, b) => (a.sStart || '9').localeCompare(b.sStart || '9') || Boolean(a.bTask) - Boolean(b.bTask) || (a.sEnd || '9').localeCompare(b.sEnd || '9')
const isOpen = (v) => v.sStatus !== 'DONE'

// Semua baris otomatis, sebelum disembunyikan atau diberi catatan oleh tim
export function autoRows(vData) {
  const { From, To, Type, Plan } = vData
  const nTo = toDay(To)
  const aAll = itemsOf(Plan)
  const bInside = (v) => (v.sStart ? v.sStart <= To && v.sEnd >= From : v.sStatus === 'PROGRESS')
  return {
    aNow: aAll.filter((v) => (bInside(v) && v.sStatus !== 'UPCOMING') || v.sStatus === 'LATE').sort(byDate),
    aNext: aAll.filter((v) => isOpen(v) && (v.sStart ? toDay(v.sStart) <= nTo + vAHEAD[Type] : v.sStatus === 'PROGRESS')).sort(byDate),
    aPhases: Plan.Phases.filter((p) => p.Start <= To && p.End >= From).map(phaseItem),
    nLeft: aAll.filter((v) => v.bTask && isOpen(v)).length,
    nFinished: aAll.filter((v) => v.bTask && v.sStatus === 'DONE' && v.sEnd && v.sEnd >= From && v.sEnd <= To).length,
  }
}

// Satu baris otomatis bisa disembunyikan di satu halaman saja. Hide = simpanan lama, berlaku untuk keduanya.
const vHIDE = { ACTIVITIES: 'HideNow', NEXT: 'HideNext' }
export const isHidden = (vRow, sPage) => Boolean(vRow?.Hide || vRow?.[vHIDE[sPage]])
export const hideRow = (vRow, sPage, bHide) => ({ Hide: false, HideNow: isHidden(vRow, 'ACTIVITIES'), HideNext: isHidden(vRow, 'NEXT'), [vHIDE[sPage]]: bHide })
// Baris buatan sendiri tinggal di halaman tempat dibuatnya. Yang lama belum punya halaman: menurut statusnya.
export const onPage = (v, sPage) => (v.sPage ? v.sPage === sPage : sPage === 'NEXT' ? v.sStatus !== 'DONE' : v.sStatus !== 'UPCOMING')
const extraDone = (v) => (v.Status === 'DONE' ? 100 : /^\d{1,2}$/.test(v.Progress ?? '') ? Number(v.Progress) : null)

// Setelah pilihan tim: yang disembunyikan hilang, catatan ditambahkan, dan baris buatan sendiri ikut
export function reportRows(vData, vContent) {
  const vAuto = autoRows(vData)
  const vRows = vContent.Rows ?? {}
  const note = (v) => ({ ...v, sRemarks: vRows[v.sKey]?.Remarks ?? '', sAction: vRows[v.sKey]?.NextAction ?? '' })
  const aExtra = (vContent.Extra ?? []).filter((v) => v.Name.trim()).map((v) => ({ sKey: v.Id, sPage: v.Page, sPhase: v.Phase ?? '', sName: v.Name, sPic: v.Pic, sStart: v.Start, sEnd: v.End || v.Start, nDone: extraDone(v), sStatus: v.Status, bTask: true, sRemarks: v.Remarks, sAction: v.NextAction }))
  return {
    ...vAuto,
    aNow: [...vAuto.aNow.filter((v) => !isHidden(vRows[v.sKey], 'ACTIVITIES')).map(note), ...aExtra.filter((v) => onPage(v, 'ACTIVITIES'))].sort(byDate),
    aNext: [...vAuto.aNext.filter((v) => !isHidden(vRows[v.sKey], 'NEXT')).map(note), ...aExtra.filter((v) => onPage(v, 'NEXT'))].sort(byDate),
  }
}

// =========================
// LAMPU STATUS: hijau bila tertinggal paling banyak 5% dari rencana, kuning sampai 15%, lebih dari itu merah
// =========================
export const vRAG = { GREEN: 'On track', YELLOW: 'Needs attention', RED: 'Off track' }
export const gapOf = ({ Plan }) => Plan.Summary.Planned - Plan.Summary.Progress
export function autoRag(vData) {
  const n = gapOf(vData)
  return n <= 5 ? 'GREEN' : n <= 15 ? 'YELLOW' : 'RED'
}
export const gapText = (n) => (n > 0 ? `${n}% behind plan` : n < 0 ? `${-n}% ahead of plan` : 'On plan')

// =========================
// RISK, ISSUE, OPEN ITEM. Yang ditutup sebelum periode ini hanya tampil di Detail.
// =========================
const vRANK = { Critical: 0, High: 1, Medium: 2, Low: 3 }
export function riskRows(vData, bAll) {
  const a = vData.Risks.filter((v) => bAll || v.Status !== 'CLOSED' || v.EndDate >= vData.From)
  const sort = (x, y) => (x.Status === 'CLOSED') - (y.Status === 'CLOSED') || (x.TargetDate || '9').localeCompare(y.TargetDate || '9') || (vRANK[x.Priority] ?? 4) - (vRANK[y.Priority] ?? 4)
  return { aRisks: a.filter((v) => v.RiskType !== sOPEN_ITEM).sort(sort), aOpen: a.filter((v) => v.RiskType === sOPEN_ITEM).sort(sort) }
}
export const dueText = (v, sToday) => {
  if (v.Status === 'CLOSED' || !v.TargetDate) return ''
  const n = toDay(v.TargetDate) - toDay(sToday)
  return n < 0 ? 'Overdue' : n === 0 ? 'Due today' : n <= 7 ? `Due in ${n} day${n > 1 ? 's' : ''}` : ''
}

// Kalimat awal untuk ringkasan. Bisa ditimpa dengan tulisan sendiri.
export function autoSummary(vData) {
  const { Plan, RecordDay } = vData
  const { nFinished } = autoRows(vData)
  const aOpen = vData.Risks.filter((v) => v.RiskType === sOPEN_ITEM && v.Status !== 'CLOSED')
  const nOver = aOpen.filter((v) => dueText(v, Plan.Today) === 'Overdue').length
  const many = (n, s, sMany = `${s}s`) => `${n} ${n === 1 ? s : sMany}`
  const { Progress, Planned, Current } = Plan.Summary
  const aLogs = RecordDay ? [] : Plan.Phases.filter((p) => p.Mode === 'LOG' && ['PROGRESS', 'LATE'].includes(p.Status)).map((p) => [p.Name, p.Logs.filter((l) => l.IsTest)])
  return [
    `The project is ${Progress}% complete, against a plan of ${Planned}%.`,
    Current.length ? `Current phase: ${Current.join(', ')}.` : Progress >= 100 ? 'All phases are completed.' : '',
    ...aLogs.map(([s, a]) => `${s}: ${a.reduce((n, l) => n + l.Passed, 0)} of ${a.reduce((n, l) => n + l.Total, 0)} scenarios have passed.`),
    nFinished ? `${many(nFinished, 'activity', 'activities')} finished in this period.` : '',
    aOpen.length ? `${many(aOpen.length, 'open item is', 'open items are')} pending${nOver ? `, ${nOver} overdue` : ''}.` : '',
  ].filter(Boolean).join(' ')
}
