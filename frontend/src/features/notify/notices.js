// Bentuk tiap jenis notifikasi: ikon, warna, kalimat, dan halaman yang dibuka saat diklik. Datanya dari backend/services/notify/notify_service.py
import { vACCESS_TEXT } from '../users/access.js'

const record = (v) => `/p/${v.Project}/log/${encodeURIComponent(v.Args.Log)}?open=${encodeURIComponent(v.Args.Id)}`
const many = (sOne, sMany) => (t, v) => t(v.Count > 1 ? sMany : sOne, { user: v.Args.User, n: v.Count, id: v.Args.Id, log: v.Args.Log, value: v.Args.Value })

// Aturan buatan Admin: data baru, atau Status menjadi sesuatu
const custom = (t, v) => (v.Args.Value ? many('ntStatus', 'ntStatusMany') : many('ntNew', 'ntNewMany'))(t, v)

// Jawaban pengajuan project: alasan bila ditolak, akses yang diubah Admin bila disetujui
function answer(t, v) {
  if (!v.Args.Yes) return v.Args.Reason ? t('rqReasonShow', { text: v.Args.Reason }) : v.Args.Title
  const aChanges = (v.Args.Changes ?? []).map((x) => `${x.Name} ${vACCESS_TEXT[x.From]} → ${vACCESS_TEXT[x.To]}`)
  return [v.Args.Title, aChanges.length && t('ntAccess', { list: aChanges.join(', ') }), v.Args.Plan && t('ntPlan')].filter(Boolean).join('. ')
}

export const vNOTICES = {
  CUSTOM: { sIcon: 'flag', sColor: 'purple', text: custom, sub: (t, v) => v.Args.Title, link: record },
  RESET: { sIcon: 'lock', sColor: 'yellow', text: (t, v) => t('ntReset', { user: v.Args.User }), sub: (t) => t('ntResetSub'), link: (v) => `/users?reset=${v.Args.UserId}` },
  REGISTER: { sIcon: 'user-check', sColor: 'blue', text: (t, v) => t('ntRegister', { user: v.Args.User }), sub: (t) => t('ntRegisterSub'), link: (v) => `/users?approve=${v.Args.UserId}` },
  PROJASK: { sIcon: 'folder', sColor: 'yellow', text: (t, v) => t('ntAsk', { user: v.Args.User, code: v.Args.Code }), sub: (t, v) => v.Args.Title, link: (v) => `/?request=${v.Args.Id}` },
  PROJANS: { sIcon: 'folder', color: (v) => (v.Args.Yes ? 'green' : 'red'), text: (t, v) => t(v.Args.Yes ? 'ntYes' : 'ntNo', { code: v.Args.Code }), sub: answer, link: (v) => (v.Args.Yes && v.Args.Open !== false ? `/p/${v.Args.Code}${v.Args.Plan ? '/timeline?new=1' : ''}` : '/'), bReload: true, bWrap: true },
  NEW: { sIcon: 'plus', sColor: 'blue', text: many('ntNew', 'ntNewMany'), sub: (t, v) => v.Args.Title, link: record },
  FAILED: { sIcon: 'issue', sColor: 'red', text: many('ntFailed', 'ntFailedMany'), sub: (t, v) => v.Args.Title, link: record },
  REOPEN: { sIcon: 'warning', sColor: 'orange', text: many('ntReopen', 'ntReopenMany'), sub: (t, v) => v.Args.Title, link: record },
  DUE: { sIcon: 'clock', sColor: 'red', text: many('ntDue', 'ntDueMany'), sub: (t, v) => v.Args.Title, link: record },
  LATE: { sIcon: 'calendar', sColor: 'red', text: (t, v) => t('ntLate', { name: v.Args.Title, n: v.Args.Percent }), sub: (t) => t('ntLateSub'), link: (v) => `/p/${v.Project}/timeline` },
  STORAGE: { sIcon: 'disk', sColor: 'red', text: (t, v) => t('ntStorage', { name: v.Args.Title, n: v.Args.Percent }), sub: (t) => t('ntStorageSub'), link: () => '/usage' },
  BACKUP: { sIcon: 'warning', sColor: 'red', text: (t, v) => t('ntBackup', { n: v.Args.Failed }), sub: (t) => t('ntBackupSub'), link: () => '/backups' },
}
