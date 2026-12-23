// Tanggal dari server (UTC) ditampilkan dalam waktu perangkat: 2026-12-23 atau 2026-12-23 21:54
const pad = (n) => String(n).padStart(2, '0')

export function formatDate(pIso) {
  if (!pIso) return '-'
  const d = new Date(pIso)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export function formatDateTime(pIso) {
  const d = new Date(pIso)
  return `${formatDate(pIso)} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}
