// Pilihan saat membuat log. Kode jenis harus sama dengan aTEST_TYPES & aISSUE_TYPES di backend/services/record/kinds.py
export const aLOG_TYPES = [
  { sType: 'UAT', sText: 'UAT', sName: 'UAT', sCode: 'UAT' },
  { sType: 'OTHER', sText: 'Checkpoint, Training, ...', sName: '', sCode: '' },
  { sType: 'SUPPORT', sText: 'Hypercare / Support', sName: 'Hypercare', sCode: 'HYP' },
  { sType: 'UT', sText: 'UT (Unit Test)', sName: 'UT', sCode: 'UT' },
  { sType: 'SIT', sText: 'SIT', sName: 'SIT Phase 2', sCode: 'SIT2' },
]
export const vUAT_TYPES = {
  UAT_INT: { sText: 'Internal', sName: 'UAT', sCode: 'UAT' },
  UAT_EXT: { sText: 'External', sName: 'List Issue', sCode: 'ISS' },
}
export const isTestType = (s) => ['UT', 'SIT', 'UAT_INT'].includes(s)
export const cleanCode = (s) => s.toUpperCase().replace(/[^A-Z0-9]/g, '').replace(/^[0-9]+/, '').slice(0, 5)

// Ikon & keterangan tiap jenis log di sidebar dan Overview
export const vLOG_LOOK = {
  UT: { sIcon: 'test', sText: 'Unit Test' },
  SIT: { sIcon: 'test', sText: 'Internal test' },
  UAT_INT: { sIcon: 'user-check', sText: 'UAT Internal' },
  UAT_EXT: { sIcon: 'issue', sText: 'UAT External' },
  OTHER: { sIcon: 'book', sText: 'Issue log' },
  SUPPORT: { sIcon: 'support', sText: 'Support' },
  RISK: { sIcon: 'warning', sText: 'Risk & Issue' },
}
