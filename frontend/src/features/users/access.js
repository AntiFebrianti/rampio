// Tingkat akses (harus sama dengan aACCESS di backend/services/auth/user_service.py)
export const aACCESS = [
  ['NONE', 'No access'],
  ['VIEW', 'View'],
  ['EDIT', 'Edit'],
  ['MANAGE', 'Manage'],
]
export const vACCESS_COLOR = { VIEW: 'blue', EDIT: 'green', MANAGE: 'orange' }
export const vACCESS_TEXT = Object.fromEntries(aACCESS)

// Isi lingkaran nama, paling banyak dua huruf. Alias dipakai bila ada: AS -> AS, MAS2 -> MA. Tanpa alias: huruf depan dua kata pertama nama.
export function initials(vUser) {
  const aWords = (vUser.Alias || vUser.DisplayName).trim().split(/\s+/)
  const s = vUser.Alias && aWords.length === 1 ? aWords[0] : aWords.map((x) => [...x][0]).join('')
  return [...s].slice(0, 2).join('').toUpperCase()
}
export const matches = (sFind, ...aText) => aText.join(' ').toLowerCase().includes(sFind.trim().toLowerCase())

// Tulisan di field PIC. Harus sama dengan join_name di backend/services/auth/pic_service.py
export const picName = (vUser, sTeam) => `${vUser.Alias || vUser.DisplayName}${sTeam ? ` (${sTeam})` : ''}`
