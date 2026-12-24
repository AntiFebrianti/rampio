// Tanggal dari server (UTC) ditampilkan dalam waktu perangkat: 2026-12-23 atau 2026-12-23 21:54
const pad = (n) => String(n).padStart(2, '0')

export function formatDate(pIso) {
  if (!pIso) return '-'
  const d = new Date(pIso)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

// 1.234.567 -> 1,2 MB
export function formatSize(pBytes) {
  const aUnits = ['B', 'KB', 'MB', 'GB']
  let n = pBytes
  let i = 0
  while (n >= 1024 && i < aUnits.length - 1) {
    n /= 1024
    i += 1
  }
  return `${n.toLocaleString('id-ID', { maximumFractionDigits: i ? 1 : 0 })} ${aUnits[i]}`
}

export function formatDateTime(pIso) {
  const d = new Date(pIso)
  return `${formatDate(pIso)} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}
