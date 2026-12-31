// TRASH PROJECT (Edit & Manage): data, gambar, dan log yang dihapus. Edit hanya melihat hapusannya sendiri dan tidak bisa menghapus permanen.
import { useCallback, useEffect, useState } from 'react'
import { Navigate, useOutletContext } from 'react-router-dom'
import { apiFetch } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import TrashTable from './TrashTable.jsx'

export default function TrashPage() {
  const { t } = usePrefs()
  const { vProject, loadLogs, loadMaster } = useOutletContext()
  const { sError, runLoad } = useAction()
  const [aItems, setItems] = useState(null)
  const iProject = vProject.ProjectId
  const load = useCallback(async () => setItems((await apiFetch(`/projects/${iProject}/trash`)).map((v) => ({ ...v, ProjectId: iProject }))), [iProject])
  const bView = vProject.Access === 'VIEW'
  useEffect(() => {
    if (!bView) runLoad(load)
  }, [bView, load, runLoad])
  if (bView) return <Navigate to={`/p/${vProject.Code}`} replace />
  const bManage = vProject.Access === 'MANAGE'
  return (
    <main className="page">
      <div>
        <h1 className="page-title">Trash</h1>
        <p className="text-muted">{t(bManage ? 'trHint' : 'trHintEdit')}</p>
      </div>
      <Notice>{sError}</Notice>
      {!aItems && !sError && <p className="text-muted">{t('loading')}</p>}
      {aItems && <TrashTable aItems={aItems} canPurge={bManage} sName="trash" onChanged={() => Promise.all([load(), loadLogs(), loadMaster()])} />}
    </main>
  )
}
