// =========================
// HISTORY: semua perubahan di project ini, terbaru dulu. Dicari dan disaring di server karena bisa sangat panjang.
// =========================
import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { useAuth } from '../../shared/AuthContext.jsx'
import { formatDateTime } from '../../shared/format.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useSticky } from '../../shared/sticky.js'
import DataTable from '../../shared/table/DataTable.jsx'
import useServerTable from '../../shared/table/useServerTable.js'
import { Button, Notice } from '../../shared/ui.jsx'
import ClearHistory from './ClearHistory.jsx'

// Tanggal menurut jam user. nAdd 1 = sampai akhir hari itu.
function dayStart(sDay, nAdd) {
  const [y, m, d] = sDay.split('-').map(Number)
  return new Date(y, m - 1, d + nAdd).toISOString()
}

const clip = (s) => s && <span className="line-clamp-4">{s}</span>

export default function HistoryPage() {
  const { t } = usePrefs()
  const { vProject } = useOutletContext()
  const { bAdmin } = useAuth()
  const [bClear, setClear] = useState(false)
  const [sFrom, setFrom] = useSticky('from', '')
  const [sTo, setTo] = useSticky('to', '')
  const vRange = new URLSearchParams()
  if (sFrom) vRange.set('since', dayStart(sFrom, 0))
  if (sTo) vRange.set('until', dayStart(sTo, 1))
  const vTable = useServerTable(`/projects/${vProject.ProjectId}/edits`, vRange.toString())
  const aColumns = [
    { sKey: 'Time', sLabel: t('time'), bNoFilter: true, sClass: 'is-top text-muted', render: (v) => formatDateTime(v.Time) },
    { sKey: 'Id', sLabel: 'ID', sClass: 'is-top font-semibold', render: (v) => v.Id },
    { sKey: 'Field', sLabel: 'Field', sClass: 'is-top', render: (v) => v.Field },
    { sKey: 'OldValue', sLabel: t('before'), bPlain: true, sClass: 'is-text is-wide is-before', render: (v) => clip(v.OldValue) },
    { sKey: 'NewValue', sLabel: t('after'), bPlain: true, sClass: 'is-text is-wide', render: (v) => clip(v.NewValue) },
    { sKey: 'User', sLabel: t('changedBy'), sClass: 'is-top', render: (v) => v.User },
  ]

  return (
    <main className="page">
      <div className="page-head">
        <div className="min-w-0 flex-1 basis-60">
          <h1 className="page-title">History</h1>
          <p className="text-muted">
            {t('historyHint')} {t('hcAuto', { n: vProject.KeepMonths })}
          </p>
        </div>
        {bAdmin && (
          <Button sKind="plain" onClick={() => setClear(true)}>
            <Icon sName="trash" />
            {t('hcTitle')}
          </Button>
        )}
      </div>
      <Notice>{vTable.sError}</Notice>
      {!vTable.bReady && !vTable.sError && <p className="text-muted">{t('loading')}</p>}
      {vTable.bReady && (
        <DataTable vTable={vTable} aColumns={aColumns} rowKey={(v) => v.EditId} sEmpty={sFrom || sTo ? undefined : t('noHistory')}>
          <span className="date-range">
            <input type="date" className="field-input" aria-label={t('dateFrom')} title={t('dateFrom')} max={sTo || undefined} value={sFrom} onChange={(e) => setFrom(e.target.value)} />
            –
            <input type="date" className="field-input" aria-label={t('dateTo')} title={t('dateTo')} min={sFrom || undefined} value={sTo} onChange={(e) => setTo(e.target.value)} />
          </span>
        </DataTable>
      )}
      {bClear && (
        <ClearHistory
          iProject={vProject.ProjectId}
          onDone={() => {
            setClear(false)
            vTable.reload()
          }}
          onClose={() => setClear(false)}
        />
      )}
    </main>
  )
}
