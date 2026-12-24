// Nama dan keterangan tiap aturan notifikasi. Kodenya sama dengan backend/services/notify/notify_rules.py
import { vLOG_LOOK } from '../logs/logTypes.js'

export const aROLES = ['VIEW', 'EDIT', 'MANAGE', 'ADMIN']

export const logName = (s) => (s === 'UT' || s === 'SIT' ? s : vLOG_LOOK[s].sText)
// Kejadian di aturan buatan sendiri: { Field: ADDED | Status | RetestStatus, Value }
export const eventName = (t, v) => (v.Field === 'ADDED' ? t('nsAdded') : t('nsBecomes', { field: v.Field === 'Status' ? 'Status' : 'Retest Status', value: v.Value }))
export const ruleName = (t, v) => (v.Custom ? `${logName(v.Custom.LogType)}: ${eventName(t, v.Custom)}` : t(`ns${v.Code}`))
export const ruleHint = (v) => (v.Custom ? 'nsCustomHint' : `ns${v.Code}Hint`)
