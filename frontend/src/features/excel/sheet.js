// Kolom Excel yang berisi data tetapi belum dipasangkan. Kolom hitungan dari export sendiri dan nomor urut tidak dihitung.
const aAUTO = ['Evidence (link)', 'Retest Round', 'Final Status', 'Mandays', 'End Date', 'Created By', 'Created Date', 'Last Updated (do not edit)']
const aNUMBERING = ['no', 'no.', 'nomor', '#', 'number']

export const usedColumns = (pSheet) => pSheet.Headers.map((_, i) => i).filter((i) => pSheet.Headers[i] || pSheet.Rows.some((v) => v.Cells[i]))

export function unusedColumns(pSheet, pMap) {
  const aTaken = Object.values(pMap)
  return usedColumns(pSheet).filter((i) => {
    const sHead = pSheet.Headers[i]
    return !aTaken.includes(i) && !aAUTO.includes(sHead) && !aNUMBERING.includes(sHead.toLowerCase()) && pSheet.Rows.some((v) => v.Cells[i])
  })
}
