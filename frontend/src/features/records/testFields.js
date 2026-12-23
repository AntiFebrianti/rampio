// =========================
// FIELD LOG BERBENTUK TES (UT, SIT, UAT Internal). sKey & sLabel harus sama dengan backend/services/record/kinds.py
// sNeed : C = wajib bila need(baris) benar, A = otomatis, O = boleh kosong. Yang selalu wajib ditentukan backend per log.
// sType : line, text, steps, choice (nilai tetap), combo (dari Master), multi (beberapa PIC), date, number, url, issue & source (ID data lain)
// show  : hanya tampil di form bila benar. column : kolomnya hanya ada bila benar di salah satu baris (tanpa column, memakai show). bMain : tampil di "Kolom utama". sHead : judul kelompok sebelum field ini di form
// =========================
export const vPRIORITY = { Critical: 'red', High: 'orange', Medium: 'yellow', Low: 'green' }
export const vTEST_STATUS = { OPEN: 'blue', PASSED: 'green', FAILED: 'red', CLOSED: 'gray' }
export const vRETEST_STATUS = { 'IN PROGRESS': 'yellow', DONE: 'blue', PASSED: 'green', REOPENED: 'purple' }
export const vTEST_TYPE = { Positive: 'green', Negative: 'red', Edge: 'purple' }
export const vFINAL_STATUS = { OPEN: 'gray', PASSED: 'green', FAILED: 'red', DONE: 'blue', REOPENED: 'purple', CLOSED: 'gray' }

const isFailed = (v) => v.Status === 'FAILED'
const isRetested = (v) => isFailed(v) && ['PASSED', 'REOPENED'].includes(v.RetestStatus)
const isFixed = (v) => isFailed(v) && ['DONE', 'PASSED', 'REOPENED'].includes(v.RetestStatus)

// Tes yang FAILED lalu lulus retest = PASSED (sama dengan final_status di backend/services/record/flow.py)
export function finalStatus(v) {
  if (v.Status !== 'FAILED') return v.Status
  return !v.RetestStatus || v.RetestStatus === 'IN PROGRESS' ? 'FAILED' : v.RetestStatus
}

export const aLEVEL_FIELDS = [
  { sKey: 'Application', sLabel: 'Application', sType: 'combo', nMax: 80, nWidth: 150, bMain: true },
  { sKey: 'Section', sLabel: 'Section', sType: 'combo', nMax: 80, nWidth: 140 },
  { sKey: 'Module', sLabel: 'Module', sType: 'combo', nMax: 80, nWidth: 160, bMain: true },
  { sKey: 'Tab', sLabel: 'Tab', sType: 'combo', nMax: 80, nWidth: 130 },
]
export const vROUND = { sKey: 'Round', sLabel: 'Retest Round', sNeed: 'A', nWidth: 130 }

export const aTEST_FIELDS = [
  { sKey: 'Id', sLabel: 'Scenario ID', sNeed: 'A', bMain: true },
  { sKey: 'Title', sLabel: 'Test Scenario', sType: 'line', nMax: 500, bMain: true, sHead: 'headScenario' },
  { sKey: 'Steps', sLabel: 'Test Steps', sType: 'steps', nMax: 5000, nWidth: 260, bMain: true },
  ...aLEVEL_FIELDS,
  { sKey: 'SourceId', sLabel: 'Source ID', sType: 'source', nMax: 20, nWidth: 140, bLink: true, sNot: 'UT' },
  { sKey: 'TestType', sLabel: 'Test Type', sType: 'choice', vColors: vTEST_TYPE, nWidth: 120 },
  { sKey: 'Priority', sLabel: 'Priority', sType: 'choice', vColors: vPRIORITY, nWidth: 120, bMain: true },
  { sKey: 'PreCondition', sLabel: 'Pre-condition', sType: 'text', nMax: 2000, nWidth: 220 },
  { sKey: 'TestData', sLabel: 'Test Data', sType: 'text', nMax: 2000, nWidth: 200 },
  { sKey: 'Expected', sLabel: 'Expected Result', sType: 'text', nMax: 5000, nWidth: 260, bMain: true },
  { sKey: 'Simulation', sLabel: 'Simulation Link', sType: 'url', nMax: 1000, nWidth: 160 },
  { sKey: 'Status', sLabel: 'Status', sType: 'choice', vColors: vTEST_STATUS, nWidth: 120, bMain: true, sHead: 'headResult' },
  { sKey: 'Pic', sLabel: 'PIC Testing', sType: 'multi', sList: 'PIC', nMax: 300, nWidth: 160, bMain: true, bAuto: true },
  { sKey: 'TestDate', sLabel: 'Tested Date', sType: 'date', nWidth: 140, bMain: true, bAuto: true },
  { sKey: 'Party', sLabel: 'Tester Party', sType: 'combo', sList: 'PARTY', nMax: 80, nWidth: 130, sOnly: 'UAT_INT' },
  { sKey: 'Actual', sLabel: 'Actual Result', sNeed: 'C', need: isFailed, sType: 'text', nMax: 5000, nWidth: 260, bMain: true },
  { sKey: 'Remarks', sLabel: 'Remarks', sNeed: 'C', need: (v) => v.Status === 'CLOSED', sType: 'text', nMax: 2000, nWidth: 220 },
  { sKey: 'RetestStatus', sLabel: 'Retest Status', sType: 'choice', vColors: vRETEST_STATUS, nWidth: 140, bMain: true, show: isFailed, sHead: 'headRetest' },
  { sKey: 'PicSolving', sLabel: 'PIC Solving', sType: 'multi', sList: 'PIC', nMax: 300, nWidth: 160, bMain: true, show: isFailed, bAuto: true },
  { sKey: 'TargetDate', sLabel: 'Target Date', sType: 'date', nWidth: 140, show: isFailed },
  { sKey: 'RootCauseCategory', sLabel: 'Root Cause Category', sType: 'combo', sList: 'ROOTCAUSE', nMax: 80, nWidth: 180, show: isFailed },
  { sKey: 'RootCause', sLabel: 'Root Cause', sType: 'text', nMax: 5000, nWidth: 240, show: isFailed },
  { sKey: 'Solution', sLabel: 'Solution', sNeed: 'C', need: (v) => isFailed(v) && ['DONE', 'PASSED'].includes(v.RetestStatus), sType: 'text', nMax: 5000, nWidth: 240, show: isFailed },
  { sKey: 'FixedDate', sLabel: 'Fixed Date', sType: 'date', nWidth: 140, bMain: true, show: isFixed, bAuto: true },
  { sKey: 'RetestBy', sLabel: 'Retest By', sType: 'multi', sList: 'PIC', nMax: 300, nWidth: 160, bMain: true, show: isRetested, bAuto: true },
  { sKey: 'RetestDate', sLabel: 'Retest Date', sType: 'date', nWidth: 140, bMain: true, show: isRetested, bAuto: true },
  { sKey: 'RetestNote', sLabel: 'Retest Note', sNeed: 'C', need: (v) => isFailed(v) && v.RetestStatus === 'REOPENED', sType: 'text', nMax: 2000, nWidth: 200, show: isRetested },
  { ...vROUND, column: isFailed, get: (v) => (isFailed(v) ? String(v.Rounds.length + 1) : '') },
  { sKey: 'Final', sLabel: 'Final Status', sNeed: 'A', vColors: vFINAL_STATUS, nWidth: 130, bMain: true, column: isFailed, get: finalStatus },
  { sKey: 'CreatedBy', sLabel: 'Created By', sNeed: 'A', nWidth: 150 },
  { sKey: 'CreatedAt', sLabel: 'Created Date', sNeed: 'A', nWidth: 130, bStamp: true },
]
