// =========================
// PERIODE LAPORAN. Weekly selalu 7 hari sebelum hari meeting: meeting Rabu 30 Des = Rabu 23 sampai Selasa 29.
// =========================
import { makeCalendar, toDay, toIso, weekday } from '../plan/workdays.js'

export const aTYPES = ['DAILY', 'WEEKLY', 'MONTHLY', 'YEARLY', 'CUSTOM']
export const vTITLES = { DAILY: 'Daily Report', WEEKLY: 'Weekly Report', MONTHLY: 'Monthly Report', YEARLY: 'Yearly Report', CUSTOM: 'Project Report' }
export const nMAX_WEEKS = 12

// Meeting terdekat berikutnya bila tinggal 3 hari atau kurang (sedang disiapkan), selain itu yang terakhir
export function meetings(sToday, nMeetingDay) {
  const nToday = toDay(sToday)
  const nNext = nToday + ((nMeetingDay - weekday(nToday) + 7) % 7)
  return { aDays: Array.from({ length: 27 }, (_, i) => toIso(nNext - i * 7)), sDefault: toIso(nNext - nToday <= 3 ? nNext : nNext - 7) }
}
export const weekOf = (sMeeting, nWeeks) => [toIso(toDay(sMeeting) - 7 * nWeeks), toIso(toDay(sMeeting) - 1)]

export function lastWorkday(sToday, vSettings) {
  const vCal = makeCalendar(vSettings)
  let n = toDay(sToday) - 1
  for (let i = 0; i < 60 && !vCal.isWork(n); i += 1) n -= 1
  return toIso(n)
}

// '2026-11' -> ['2026-11-01', '2026-11-30']
export function monthOf(sMonth) {
  const [y, m] = sMonth.split('-').map(Number)
  return [`${sMonth}-01`, new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10)]
}
export const lastMonth = (sToday) => toIso(toDay(`${sToday.slice(0, 7)}-01`) - 1).slice(0, 7)

// Minggu ke berapa sejak project mulai
export const weekNo = (sDay, sStart) => Math.max(1, Math.floor((toDay(sDay) - toDay(sStart)) / 7) + 1)

const part = (s, vOpt) => new Date(`${s}T00:00:00Z`).toLocaleDateString('en-GB', { ...vOpt, timeZone: 'UTC' })
export const longDate = (s) => part(s, { day: 'numeric', month: 'long', year: 'numeric' })
export const dayMonth = (s) => part(s, { day: 'numeric', month: 'short' }).replace('Sept', 'Sep')

// 23 to 29 December 2026
export function rangeText(sFrom, sTo) {
  if (sFrom === sTo) return longDate(sTo)
  if (sFrom.slice(0, 7) === sTo.slice(0, 7)) return `${Number(sFrom.slice(8))} to ${longDate(sTo)}`
  return `${sFrom.slice(0, 4) === sTo.slice(0, 4) ? part(sFrom, { day: 'numeric', month: 'long' }) : longDate(sFrom)} to ${longDate(sTo)}`
}

export function periodText({ Type, From, To }, sStart) {
  if (Type === 'MONTHLY') return part(To, { month: 'long', year: 'numeric' })
  if (Type === 'YEARLY') return To.slice(0, 4)
  if (Type !== 'WEEKLY') return rangeText(From, To)
  const [a, b] = [weekNo(From, sStart), weekNo(To, sStart)]
  const nWeeks = Math.round((toDay(To) - toDay(From) + 1) / 7)
  return `${nWeeks > 1 ? `Week ${Math.max(1, b - nWeeks + 1)} to ${b}` : `Week ${b === a ? a : b}`}, covering ${rangeText(From, To)}`
}
