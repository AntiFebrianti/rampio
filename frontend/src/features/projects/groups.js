// =========================
// MENCARI, MENGURUTKAN, DAN MENGELOMPOKKAN PROJECT menurut kategori. Yang belum dikategorikan paling bawah.
// =========================
import { keyOf } from '../../shared/table/useTable.js'

export const sNONE = '-'
export const vSORTS = {
  USED: (a, b) => String(b.LastUsed ?? '').localeCompare(String(a.LastUsed ?? '')) || a.Name.localeCompare(b.Name),
  NAME: (a, b) => a.Name.localeCompare(b.Name),
  ID: (a, b) => a.CategoryId.localeCompare(b.CategoryId) || a.Name.localeCompare(b.Name),
}

const has = (v, sFind) => keyOf([v.Name, v.Code, v.CategoryId, v.Category?.Name ?? ''].join('\n')).includes(sFind)

export function groupProjects(aProjects, sQuery, sSort) {
  const vGroups = new Map()
  for (const v of aProjects.filter((x) => has(x, keyOf(sQuery))).sort(vSORTS[sSort])) {
    const vCat = v.Category ?? { Id: sNONE, Name: '', Order: Infinity }
    if (!vGroups.has(vCat.Id)) vGroups.set(vCat.Id, { ...vCat, aRows: [] })
    vGroups.get(vCat.Id).aRows.push(v)
  }
  return [...vGroups.values()].sort((a, b) => a.Order - b.Order)
}
