// =========================
// LIMA BAGIAN DI HALAMAN MASTER, berurutan dari yang harus diisi dulu.
// Nama daftar harus sama dengan vLABELS di backend/services/master/value_service.py
// =========================
import { vISSUE_STATUS, vSEVERITY } from '../records/issueFields.js'
import { vPRIORITY, vRETEST_STATUS, vTEST_STATUS, vTEST_TYPE } from '../records/testFields.js'

export const aSECTIONS = [
  { sKey: 'masterApps' },
  { sKey: 'masterPeople', aLists: [['PIC', 'PIC'], ['PARTY', 'Party']] },
  { sKey: 'masterReport', aLists: [['SOURCE', 'Source'], ['CATEGORY', 'Issue Category'], ['CHANNEL', 'Channel']] },
  { sKey: 'masterSolve', aLists: [['ROOTCAUSE', 'Root Cause Category'], ['RESOLUTION', 'Resolution']] },
  { sKey: 'masterFixed', aFixed: [['Test Status', vTEST_STATUS], ['Retest Status', vRETEST_STATUS], ['Issue Status', vISSUE_STATUS], ['Priority', vPRIORITY], ['Severity', vSEVERITY], ['Test Type', vTEST_TYPE]] },
]
