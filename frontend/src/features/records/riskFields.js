// =========================
// FIELD RISK, ISSUE, DAN OPEN ITEM untuk laporan. Impact dan How to Resolve tidak dipakai Open Item. Nama dan urutannya sama dengan vRISK_FIELDS di backend.
// Field lain yang jarang dipakai (Application, Category, ...) tersembunyi, dan bisa dinyalakan lewat Atur log.
// =========================
import { aLEVEL_FIELDS, vPRIORITY } from './testFields.js'

export const vRISK_STATUS = { OPEN: 'red', 'IN PROGRESS': 'yellow', MONITORED: 'blue', CLOSED: 'gray' }
export const vRISK_TYPES = { Risk: 'yellow', Issue: 'red', 'Open Item': 'blue' }
export const sOPEN_ITEM = 'Open Item'
const isRisk = (v) => v.RiskType !== sOPEN_ITEM
const nSOON = 3 // hari
const nDAY = 864e5

const today = () => new Date().setHours(0, 0, 0, 0)
const toDay = (s) => new Date(`${s}T00:00`).getTime()

// OVERDUE / DUE SOON, selama belum ditutup
export function dueOf(v) {
  if (!v.TargetDate || v.Status === 'CLOSED') return ''
  const nLeft = Math.round((toDay(v.TargetDate) - today()) / nDAY)
  return nLeft < 0 ? 'OVERDUE' : nLeft <= nSOON ? 'DUE SOON' : ''
}
export const waitingDays = (v) => (v.RaisedDate ? String(Math.max(0, Math.round(((v.EndDate ? toDay(v.EndDate) : today()) - toDay(v.RaisedDate)) / nDAY))) : '')

export const aRISK_FIELDS = [
  { sKey: 'Id', sLabel: 'Risk ID', sNeed: 'A', bMain: true },
  { sKey: 'RiskType', sLabel: 'Type', sType: 'choice', vColors: vRISK_TYPES, nWidth: 110, bMain: true, sHead: 'headReport' },
  { sKey: 'Title', sLabel: 'Description', sType: 'line', nMax: 500, nWidth: 260, bMain: true },
  { sKey: 'Description', sLabel: 'Detail', sType: 'text', nMax: 5000, nWidth: 260, bWide: true },
  { sKey: 'AssignedParty', sLabel: 'Owner', sType: 'combo', sList: 'PARTY', nMax: 80, nWidth: 140, bMain: true },
  { sKey: 'RaisedParty', sLabel: 'Raised By', sType: 'combo', sList: 'PARTY', nMax: 80, nWidth: 140, bMain: true },
  { sKey: 'RaisedDate', sLabel: 'Raised At', sType: 'date', nWidth: 140, bMain: true, bAuto: true },
  { sKey: 'TargetDate', sLabel: 'Due Date', sType: 'date', nWidth: 140, bMain: true },
  { sKey: 'Due', sLabel: 'Due', sNeed: 'A', vColors: { OVERDUE: 'red', 'DUE SOON': 'orange' }, nWidth: 120, bMain: true, get: dueOf },
  { sKey: 'Impact', sLabel: 'Impact', sType: 'text', nMax: 5000, nWidth: 260, bMain: true, show: isRisk },
  { sKey: 'Solution', sLabel: 'How to Resolve', sType: 'text', nMax: 5000, nWidth: 260, bMain: true, show: isRisk },
  { sKey: 'Priority', sLabel: 'Priority', sType: 'choice', vColors: vPRIORITY, nWidth: 115, bMain: true },
  { sKey: 'Status', sLabel: 'Status', sType: 'choice', vColors: vRISK_STATUS, nWidth: 140, bMain: true, sHead: 'headWork' },
  { sKey: 'PicSolving', sLabel: 'PIC', sType: 'multi', sList: 'PIC', nMax: 300, nWidth: 160, bMain: true },
  { sKey: 'Remarks', sLabel: 'Remarks', sType: 'text', nMax: 2000, nWidth: 220 },
  { sKey: 'RaisedBy', sLabel: 'Raised By (Name)', sType: 'multi', sList: 'PIC', nMax: 300, nWidth: 160 },
  { sKey: 'Category', sLabel: 'Issue Category', sType: 'combo', sList: 'CATEGORY', nMax: 80, nWidth: 160 },
  ...aLEVEL_FIELDS.map((f) => ({ ...f, bMain: false })),
  { sKey: 'Aging', sLabel: 'Age (Days)', sNeed: 'A', nWidth: 130, bMain: true, get: waitingDays },
  { sKey: 'EndDate', sLabel: 'Closed Date', sNeed: 'A', nWidth: 125 },
  { sKey: 'CreatedBy', sLabel: 'Created By', sNeed: 'A', nWidth: 150 },
]
