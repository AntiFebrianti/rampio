// =========================
// HARI KERJA, untuk hitungan langsung di form. Rumusnya harus sama dengan backend/services/plan/workdays.py
// Tanggal ditulis 2027-01-04 dan dihitung sebagai nomor hari, jadi tidak terpengaruh zona waktu.
// =========================
const nDAY = 86_400_000
export const toDay = (sIso) => Math.round(Date.parse(`${sIso}T00:00:00Z`) / nDAY)
export const toIso = (nDay) => new Date(nDay * nDAY).toISOString().slice(0, 10)
export const weekday = (nDay) => (nDay + 3) % 7 // Senin = 0
export const isDate = (s) => /^\d{4}-\d\d-\d\d$/.test(s) && s >= '2000' && s < '2101'

// Alasan tanggalnya belum bisa disimpan (kunci teks), kosong = tidak ada masalah atau belum diisi
export const spanProblem = (sStart, sEnd) => ([sStart, sEnd].some((s) => s && !isDate(s)) ? 'spanYear' : sStart && sEnd && sEnd < sStart ? 'spanOrder' : '')

export function makeCalendar({ Workdays, Holidays }) {
  const aOff = Holidays.filter((v) => isDate(v.From) && isDate(v.To)).map((v) => [toDay(v.From), toDay(v.To), v.Name])
  const holiday = (n) => aOff.find(([a, b]) => n >= a && n <= b)
  const isWork = (n) => Workdays.includes(weekday(n)) && !holiday(n)
  const snap = (n) => {
    for (let i = 0; i < 20_000 && !isWork(n); i += 1) n += 1
    return n
  }
  return {
    isWork, holiday, snap,
    count(a, b) {
      let nDays = 0
      for (let n = a; n <= b; n += 1) if (isWork(n)) nDays += 1
      return nDays
    },
    finish(nStart, nDays) {
      let n = snap(nStart)
      for (let i = 1; i < nDays; i += 1) n = snap(n + 1)
      return n
    },
  }
}

// 4 Jan, atau 4 Jan 2027
export function shortDate(sIso, sLang, bYear) {
  return new Date(`${sIso}T00:00:00Z`).toLocaleDateString(sLang === 'ID' ? 'id-ID' : 'en-GB', { day: 'numeric', month: 'short', ...(bYear && { year: 'numeric' }), timeZone: 'UTC' })
}

export const vZOOM = { DAY: 28, WEEK: 11, MONTH: 4 } // lebar satu hari dalam piksel

// Dari hari Senin sebelum tanggal pertama sampai Minggu setelah tanggal terakhir
export function rangeOf(vPlan) {
  const aAll = [vPlan.Settings, ...vPlan.Phases.flatMap((p) => [p, ...p.Activities])]
  const aDays = aAll.filter((v) => v.Start) // aktivitas bisa belum bertanggal
  const nFrom = Math.min(...aDays.map((v) => toDay(v.Start)))
  const nTo = Math.max(...aDays.map((v) => toDay(v.End)))
  return [nFrom - weekday(nFrom), nTo + 13 - weekday(nTo)]
}
