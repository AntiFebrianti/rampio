// =========================
// PROPERTIES > BACKUP: daftar backup satu project. Admin & Manage bisa membuat, hanya Admin yang bisa restore.
// =========================
import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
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
import RestoreDialog from './RestoreDialog.jsx'

const vKINDS = { AUTO: 'Automatic', MANUAL: 'Manual', BEFORE: 'Before Restore' }
const aNONE = []

export default function BackupPanel({ vProject }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { loadLogs, loadMaster } = useOutletContext()
  const { bBusy, sError, run, runLoad } = useAction()
  const [vList, setList] = useState(null)
  const [vPick, setPick] = useState(null) // backup yang akan dipulihkan
  const sPath = `/projects/${vProject.ProjectId}/backups`

  useEffect(() => {
    runLoad(async () => setList(await apiFetch(sPath)))
  }, [sPath, runLoad])

  const aColumns = [
    { sKey: 'At', sLabel: 'Time', sClass: 'font-semibold', get: (v) => formatDateTime(v.At) },
    { sKey: 'Kind', sLabel: 'Type', get: (v) => vKINDS[v.Kind], render: (v) => <span className="chip chip-gray">{vKINDS[v.Kind]}</span> },
    { sKey: 'User', sLabel: 'Made By', get: (v) => v.User },
    number('Rows', 'Rows'),
    number('Logs', 'Logs'),
    number('Phases', 'Phases'),
    number('Size', 'Size', formatSize),
    ...(vList?.CanRestore ? [{ sKey: 'Restore', sLabel: '', bPlain: true, get: () => '', render: (v) => <Button bSmall sKind="plain" onClick={() => setPick(v)}>Restore</Button> }] : []),
  ]
  const vTable = useTable(vList?.Items ?? aNONE, aColumns, 'backups')
  const make = () =>
    run(async () => {
      setList(await apiPost(sPath))
      toast(t('bkMade', { name: vProject.Name }))
    })
  async function done(nRows) {
    setPick(null)
    toast(t('bkRestored', { n: nRows }))
    await run(async () => {
      const [v] = await Promise.all([apiFetch(sPath), loadLogs(), loadMaster()])
      setList(v)
    })
  }

  if (!vList) return sError ? <Notice>{sError}</Notice> : <p className="text-muted">{t('loading')}</p>
  if (!vList.On) return <NotConnected />
  return (
    <section className="grid gap-4">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1 basis-64">
          <h2 className="text-lg font-bold">Backup</h2>
          <p className="text-muted">{t(vList.Auto ? 'bkHint' : 'bkHintLaptop')} {t('bkNoPictures')}</p>
        </div>
        <Button bBusy={bBusy} onClick={make}>
          {t('bkNow')}
        </Button>
      </div>
      <Notice>{sError}</Notice>
      <DataTable vTable={vTable} aColumns={aColumns} rowKey={(v) => v.Name} sEmpty={t('bkEmpty')} />
      {!vList.CanRestore && <p className="text-muted">{t('bkAdminOnly')}</p>}
      {vPick && <RestoreDialog vProject={vProject} sPath={`${sPath}/${vPick.Name}`} vItem={vPick} onDone={done} onClose={() => setPick(null)} />}
    </section>
  )
}
