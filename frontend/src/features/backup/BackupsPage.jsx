// =========================
// BACKUP SEMUA PROJECT (Admin): kapan terakhir, mana yang gagal, dan membuat backup semuanya sekaligus. Restore dilakukan dari project-nya.
// =========================
import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiFetch, apiPost } from '../../shared/api.service.js'
import { formatDateTime, formatSize } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import DataTable from '../../shared/table/DataTable.jsx'
import useTable from '../../shared/table/useTable.js'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { number } from './columns.jsx'
import NotConnected from './NotConnected.jsx'

const vSTATES = { OK: ['OK', 'chip-green'], FAILED: ['Failed', 'chip-red'], NONE: ['No Backup', 'chip-gray'] }
const aNONE = []

export default function BackupsPage() {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run, runLoad } = useAction()
  const [vData, setData] = useState(null)
  const [vStep, setStep] = useState(null) // { n, m, sCode } selama "Backup semua"
  const load = async () => setData(await apiFetch('/backups'))
  useEffect(() => {
    runLoad(async () => setData(await apiFetch('/backups')))
  }, [runLoad])

  // Satu per satu supaya tidak melewati batas waktu server. Yang gagal tidak menghentikan yang lain.
  const make = (aProjects) =>
    run(async () => {
      const aFailed = []
      try {
        for (const [i, v] of aProjects.entries()) {
          setStep({ n: i + 1, m: aProjects.length, sCode: v.Code })
          try {
            await apiPost(`/projects/${v.ProjectId}/backups`)
          } catch (e) {
            if (e.sCode !== 'BACKUP_WAIT') aFailed.push(v.Code) // baru saja di-backup = sudah aman
            if (aProjects.length === 1) throw e
          }
        }
      } finally {
        setStep(null)
      }
      await load()
      if (aFailed.length) toast(t('bkSomeFailed', { list: aFailed.join(', ') }), 'error')
      else toast(aProjects.length === 1 ? t('bkMade', { name: aProjects[0].Name }) : t('bkMadeAll', { n: aProjects.length }))
    })

  const aColumns = useMemo(
    () => [
      { sKey: 'Code', sLabel: 'ID', sClass: 'font-semibold', get: (v) => v.Code },
      { sKey: 'Name', sLabel: 'Project', get: (v) => v.Name },
      { sKey: 'LastAt', sLabel: 'Last Backup', get: (v) => (v.LastAt ? formatDateTime(v.LastAt) : '') },
      {
        sKey: 'State', sLabel: 'Status', get: (v) => vSTATES[v.State][0],
        render: (v) => (
          <>
            <span className={`chip ${vSTATES[v.State][1]}`}>{vSTATES[v.State][0]}</span>
            {v.FailedSince && <small className="block text-muted">{t('bkSince', { date: formatDateTime(v.FailedSince) })}</small>}
          </>
        ),
      },
      number('Count', 'Backups'),
      number('Size', 'Size', formatSize),
    ],
    [t],
  )
  const aAll = [
    ...aColumns,
    {
      sKey: 'Do', sLabel: '', bPlain: true, get: () => '',
      render: (v) => (
        <span className="flex flex-wrap justify-end gap-2 max-md:justify-start">
          <Button bSmall sKind="plain" disabled={bBusy} onClick={() => make([v])}>
            {t('bkNow')}
          </Button>
          <Link to={`/p/${v.Code}/properties/backups`} className="btn btn-plain btn-small">
            {t('bkSee')}
          </Link>
        </span>
      ),
    },
  ]
  const vTable = useTable(vData?.Projects ?? aNONE, aAll, 'allbackups')

  return (
    <main className="page">
      <div className="page-head">
        <div className="min-w-0 flex-1">
          <h1 className="page-title">Backup</h1>
          <p className="text-muted">
            {vData?.On && t('bkPlace', { place: vData.Place, size: formatSize(vData.Size) })} {vData?.On && t(vData.Auto ? 'bkHint' : 'bkHintLaptop')}
          </p>
        </div>
        {vData?.On && vData.Projects.length > 0 && (
          <Button disabled={bBusy} onClick={() => make(vData.Projects)}>
            {vStep ? `${vStep.sCode} ${vStep.n} / ${vStep.m}` : t('bkEvery')}
          </Button>
        )}
      </div>
      <Notice>{sError}</Notice>
      {!vData && !sError && <p className="text-muted">{t('loading')}</p>}
      {vData && !vData.On && <NotConnected />}
      {vData?.On && <DataTable vTable={vTable} aColumns={aAll} rowKey={(v) => v.ProjectId} sEmpty={t('noProjectsAdmin')} />}
    </main>
  )
}
