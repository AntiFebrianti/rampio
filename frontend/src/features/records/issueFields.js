// =========================
// FIELD LOG BERBENTUK LAPORAN (UAT External, Support / Hypercare, log lain). Penjelasan sNeed dan lainnya ada di testFields.js
// =========================
import { aLEVEL_FIELDS, vPRIORITY, vROUND } from './testFields.js'

export const vISSUE_STATUS = { OPEN: 'red', 'IN PROGRESS': 'yellow', DONE: 'blue', PASSED: 'green', REOPENED: 'purple', CLOSED: 'gray' }
export const vSEVERITY = { Critical: 'red', Major: 'orange', Minor: 'yellow', Low: 'green', 'N/A': 'gray' }

const nHOURS_PER_DAY = 8
// Rumusnya harus sama persis dengan mandays() di backend (export_service.py)
export const mandays = (sHours) => (sHours ? String(Math.floor((Number(sHours) * 1000) / nHOURS_PER_DAY + 0.5) / 1000) : '')
const isStarted = (v) => v.Status !== 'OPEN'
const isFixed = (v) => ['DONE', 'PASSED', 'REOPENED'].includes(v.Status)
const isRetested = (v) => v.Status === 'PASSED' || v.Status === 'REOPENED'

// Umur issue dalam hari: dari Raised Date sampai End Date, atau sampai hari ini
function aging(v) {
  const dEnd = v.EndDate ? new Date(`${v.EndDate}T00:00`) : new Date()
  return v.RaisedDate ? String(Math.max(0, Math.round((dEnd.setHours(0, 0, 0, 0) - new Date(`${v.RaisedDate}T00:00`)) / 864e5))) : ''
}

export const aISSUE_FIELDS = [
  { sKey: 'Id', sLabel: 'Issue ID', sNeed: 'A', bMain: true },
  { sKey: 'Title', sLabel: 'Issue Title', sType: 'line', nMax: 500, bMain: true, sHead: 'headReport' },
  { sKey: 'Description', sLabel: 'Description', sType: 'text', nMax: 5000, nWidth: 280, bMain: true, bWide: true },
  ...aLEVEL_FIELDS,
  { sKey: 'RaisedBy', sLabel: 'Raised By', sType: 'multi', sList: 'PIC', nMax: 300, nWidth: 160, bMain: true },
  { sKey: 'RaisedParty', sLabel: 'Raised Party', sType: 'combo', sList: 'PARTY', nMax: 80, nWidth: 130 },
  { sKey: 'RaisedDate', sLabel: 'Raised Date', sType: 'date', nWidth: 140, bMain: true, bAuto: true },
  { sKey: 'Source', sLabel: 'Source', sType: 'combo', sList: 'SOURCE', nMax: 80, nWidth: 130, bMain: true },
  { sKey: 'SourceId', sLabel: 'Source ID', sType: 'source', nMax: 20, nWidth: 140, bLink: true },
  { sKey: 'Channel', sLabel: 'Channel', sType: 'combo', sList: 'CHANNEL', nMax: 80, nWidth: 120, bMain: true },
  { sKey: 'Category', sLabel: 'Issue Category', sType: 'combo', sList: 'CATEGORY', nMax: 80, nWidth: 160, bMain: true },
  { sKey: 'Severity', sLabel: 'Severity', sType: 'choice', vColors: vSEVERITY, nWidth: 115, bMain: true },
  { sKey: 'Priority', sLabel: 'Priority', sType: 'choice', vColors: vPRIORITY, nWidth: 115, bMain: true },
  { sKey: 'Simulation', sLabel: 'Simulation Link', sType: 'url', nMax: 1000, nWidth: 160 },
  { sKey: 'Scenario', sLabel: 'Test Scenario', sType: 'line', nMax: 500, nWidth: 220, bWide: true, sHead: 'headOptional' },
  { sKey: 'Steps', sLabel: 'Test Steps', sType: 'steps', nMax: 5000, nWidth: 260 },
  { sKey: 'Expected', sLabel: 'Expected Result', sType: 'text', nMax: 5000, nWidth: 260, bWide: true },
  { sKey: 'Status', sLabel: 'Status', sType: 'choice', vColors: vISSUE_STATUS, nWidth: 140, bMain: true, sHead: 'headWork' },
  { sKey: 'AssignedParty', sLabel: 'Assigned Party', sType: 'combo', sList: 'PARTY', nMax: 80, nWidth: 140 },
  { sKey: 'PicSolving', sLabel: 'PIC Solving', sType: 'multi', sList: 'PIC', nMax: 300, nWidth: 160, bMain: true, bAuto: true },
  { sKey: 'TargetDate', sLabel: 'Target Date', sType: 'date', nWidth: 140, bMain: true },
  { sKey: 'Activity', sLabel: 'Activity', sType: 'text', nMax: 5000, nWidth: 240, bMain: true },
  { sKey: 'Hours', sLabel: 'Hours', sType: 'number', nMax: 8, nWidth: 90, bMain: true },
  { sKey: 'Mandays', sLabel: 'Mandays', sNeed: 'A', nWidth: 110, bMain: true, sWith: 'Hours', get: (v) => mandays(v.Hours) },
  { sKey: 'RootCauseCategory', sLabel: 'Root Cause Category', sType: 'combo', sList: 'ROOTCAUSE', nMax: 80, nWidth: 180 },
  { sKey: 'Resolution', sLabel: 'Resolution', sType: 'combo', sList: 'RESOLUTION', nMax: 80, nWidth: 150 },
  { sKey: 'DuplicateOf', sLabel: 'Duplicate Of', sNeed: 'C', need: (v) => v.Resolution === 'Duplicate', sType: 'issue', nMax: 20, nWidth: 140, bLink: true, show: (v) => v.Resolution === 'Duplicate' || Boolean(v.DuplicateOf) },
  { sKey: 'RootCause', sLabel: 'Root Cause', sType: 'text', nMax: 5000, nWidth: 240, bMain: true },
  { sKey: 'Solution', sLabel: 'Solution', sNeed: 'C', need: (v) => v.Status === 'DONE' || v.Status === 'PASSED', sType: 'text', nMax: 5000, nWidth: 240, bMain: true },
  { sKey: 'Remarks', sLabel: 'Remarks', sNeed: 'C', need: (v) => v.Status === 'CLOSED', sType: 'text', nMax: 2000, nWidth: 220 },
  { sKey: 'FixedDate', sLabel: 'Fixed Date', sType: 'date', nWidth: 140, bMain: true, show: isFixed, bAuto: true, sHead: 'headRetestIssue' },
  { sKey: 'RetestBy', sLabel: 'Retest By', sType: 'multi', sList: 'PIC', nMax: 300, nWidth: 160, bMain: true, show: isRetested, bAuto: true },
  { sKey: 'RetestDate', sLabel: 'Retest Date', sType: 'date', nWidth: 140, bMain: true, show: isRetested, bAuto: true },
  { sKey: 'RetestNote', sLabel: 'Retest Note', sNeed: 'C', need: (v) => v.Status === 'REOPENED', sType: 'text', nMax: 2000, nWidth: 200, show: isRetested },
  { ...vROUND, get: (v) => (isStarted(v) && v.Status !== 'CLOSED' ? String(v.Rounds.length + 1) : '') },
  { sKey: 'EndDate', sLabel: 'End Date', sNeed: 'A', nWidth: 125 },
  { sKey: 'Aging', sLabel: 'Aging (Days)', sNeed: 'A', nWidth: 125, bMain: true, get: aging },
  { sKey: 'CreatedBy', sLabel: 'Created By', sNeed: 'A', nWidth: 150 },
]
