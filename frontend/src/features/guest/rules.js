// =========================
// YANG BOLEH DIUBAH CLIENT. Harus sama dengan backend/services/guest/guest_rules.py (yang menentukan tetap backend).
// =========================
const aRETEST_FIELDS = ['Remarks', 'RetestBy', 'RetestDate', 'RetestNote']
const aTEST_EDIT = ['Status', 'Actual', 'Pic', 'TestDate', 'Party', 'RetestStatus', ...aRETEST_FIELDS]
const aISSUE_EDIT = ['Status', ...aRETEST_FIELDS]
const aREPORT = ['Title', 'Description', 'Application', 'Section', 'Module', 'Tab', 'RaisedBy', 'RaisedParty', 'RaisedDate', 'Source', 'Channel', 'Category', 'Severity', 'Priority', 'Simulation', 'Scenario', 'Steps', 'Expected', 'Remarks']
const aRETESTABLE = ['DONE', 'PASSED', 'REOPENED']

export const isMine = (vUser, pCreatedById, pCreatedBy) => pCreatedById === vUser.UserId && (!vUser.Guest || pCreatedBy.startsWith(`${vUser.Guest} (`))

// pRow kosong = sedang membuat issue baru
export function guestCan(vKind, f, pRow, vUser) {
  const bReport = aREPORT.includes(f.sKey) || Boolean(f.bCustom)
  if (!pRow) return bReport
  if (vKind.bTest) {
    if (f.sKey === 'Status') return pRow.Status !== 'CLOSED' && !aRETESTABLE.includes(pRow.RetestStatus)
    if (f.sKey === 'RetestStatus') return aRETESTABLE.includes(pRow.RetestStatus)
    return aTEST_EDIT.includes(f.sKey)
  }
  if (f.sKey === 'Status') return aRETESTABLE.includes(pRow.Status)
  return aISSUE_EDIT.includes(f.sKey) || (bReport && pRow.Status === 'OPEN' && isMine(vUser, pRow.CreatedById, pRow.CreatedBy))
}

// Pilihan status dipersempit: client menilai hasilnya, tim yang menentukan DONE dan CLOSED. pRow = isi saat ini, nilainya selalu ikut ditampilkan.
export function guestField(vKind, f, pRow) {
  if (f.sKey === 'Status' && vKind.bTest) return { ...f, aOrder: f.aOrder.filter((s) => s !== 'CLOSED' || pRow?.Status === s) }
  if (f.sKey !== (vKind.bTest ? 'RetestStatus' : 'Status')) return f
  return { ...f, sNeed: 'M', aOrder: f.aOrder.filter((s) => s === 'PASSED' || s === 'REOPENED' || pRow?.[f.sKey] === s) }
}
