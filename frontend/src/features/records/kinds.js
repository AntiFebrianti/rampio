// =========================
// MENYUSUN FIELD SEBUAH LOG: field dasar + pengaturan log dari server (nama, field tersembunyi, field buatan sendiri)
// =========================
import { percentOf } from '../logs/logStats.js'
import { formatDate } from '../../shared/format.js'
import { aISSUE_FIELDS, vISSUE_STATUS } from './issueFields.js'
import { aRISK_FIELDS, vRISK_STATUS } from './riskFields.js'
import { aTEST_FIELDS, finalStatus, vFINAL_STATUS } from './testFields.js'

const vCUSTOM_TYPE = { LINE: 'line', TEXT: 'text', DATE: 'date', NUMBER: 'number', CHOICE: 'choice' }
const vCUSTOM_MAX = { LINE: 500, TEXT: 5000, NUMBER: 20 }

const customField = (v) => ({ sKey: v.Key, sLabel: v.Label, sType: vCUSTOM_TYPE[v.Type], nMax: vCUSTOM_MAX[v.Type], nWidth: v.Type === 'TEXT' ? 220 : 150, bMain: true, bCustom: true, bHidden: v.Hidden })

// Semua field, termasuk yang disembunyikan (dipakai Atur field)
export function allFields(vLog) {
  const aBase = (vLog.IsTest ? aTEST_FIELDS : vLog.Type === 'RISK' ? aRISK_FIELDS : aISSUE_FIELDS).filter((f) => (!f.sOnly || f.sOnly === vLog.Type) && f.sNot !== vLog.Type)
  const aAll = [...aBase.map((f) => ({ ...f, bHidden: vLog.Hidden.includes(f.sWith ?? f.sKey) })), ...vLog.Custom.map(customField)]
  return aAll.map((f, i) => ({
    ...f,
    sHead: f.bCustom && i === aBase.length ? 'headCustom' : f.sHead,
    sOriginal: f.sLabel,
    sLabel: vLog.Labels[f.sKey] ?? f.sLabel,
    sNeed: vLog.Required.includes(f.sKey) ? 'M' : (f.sNeed ?? 'O'),
    aOrder: vLog.Choices[f.sKey] ?? (f.vColors && Object.keys(f.vColors)),
    // get(baris) = teks yang tampil, dicari, difilter, dan diurutkan
    get: f.get ?? (f.bStamp ? (v) => (v[f.sKey] ? formatDate(v[f.sKey]) : '') : (v) => v[f.sKey] ?? ''),
  }))
}

export function buildKind(vLog) {
  const bTest = vLog.IsTest
  const bRisk = vLog.Type === 'RISK'
  return {
    bTest,
    bRisk,
    sLog: vLog.Code,
    sPrefix: bTest ? 'scenario' : bRisk ? 'risk' : 'issue',
    aFields: allFields(vLog).filter((f) => !f.bHidden),
    aTags: bTest ? ['Priority', 'RetestStatus'] : bRisk ? ['RiskType', 'Priority'] : ['Severity', 'Priority', 'Category'],
    person: (v) => (bTest ? v.Pic : v.PicSolving || v.RaisedBy),
    vNew: bTest ? { Priority: 'Medium', Status: 'OPEN' } : bRisk ? { RiskType: 'Risk', Status: 'OPEN', AssignedParty: 'Client' } : { Status: 'OPEN', ...(vLog.Type === 'UAT_EXT' ? { RaisedParty: 'Client', Source: 'Client Scenario' } : {}) },
  }
}

export const isNeeded = (f, pRow) => f.sNeed === 'M' || (f.sNeed === 'C' && f.need(pRow))
export const missingFields = (aFields, pRow) => aFields.filter((f) => isNeeded(f, pRow) && !pRow[f.sKey]?.trim())

// Kolom perbaikan & retest baru muncul di tabel setelah ada baris yang membutuhkannya (misalnya FAILED)
export function columnsFor(aFields, aRows) {
  return aFields.filter((f) => {
    const need = f.column ?? f.show
    return !need || aRows.some(need)
  })
}
export const canEdit = (f, pRow) => Boolean(f.sType) && (!f.show || f.show(pRow))

// 'MYF-ISS-0001, MYF-TRN-0002' -> [{ sId, sPath }]
export function readIds(pText) {
  return (pText ?? '').split(/[,\s]+/).flatMap((sId) => {
    const sLog = /^[A-Z0-9]+-([A-Z][A-Z0-9]{1,4})-\d+$/.exec(sId)?.[1]
    return sLog ? [{ sId, sPath: `log/${sLog}` }] : []
  })
}

// Angka ringkasan di atas tabel, menurut hasil akhir. Dibulatkan ke bawah, sama dengan passRate di Overview. Pass rate = PASSED dibagi semua yang dikerjakan (CLOSED tidak dihitung).
export function summarize(vLog, aRows) {
  const vColors = vLog.IsTest ? vFINAL_STATUS : vLog.Type === 'RISK' ? vRISK_STATUS : vISSUE_STATUS
  const vCount = Object.fromEntries(Object.keys(vColors).map((s) => [s, 0]))
  for (const v of aRows) vCount[vLog.IsTest ? finalStatus(v) : v.Status] += 1
  if (!vLog.Choices.Status.includes('CLOSED')) delete vCount.CLOSED
  const nWorked = aRows.length - (vCount.CLOSED ?? 0)
  if (vLog.Type === 'RISK') return { vCount, vColors, sValue: String(nWorked), sName: 'Still Open', sHow: 'Total − CLOSED' }
  if (!vLog.IsTest) return { vCount, vColors, sValue: String(nWorked - vCount.PASSED), sName: 'Still Open', sHow: 'Total − PASSED − CLOSED' }
  return { vCount, vColors, sValue: nWorked ? `${percentOf(vCount.PASSED, nWorked)}%` : '–', sName: 'Pass Rate', sHow: 'Final Status PASSED ÷ (Total − CLOSED)' }
}
