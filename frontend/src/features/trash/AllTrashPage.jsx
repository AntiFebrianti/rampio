// TRASH SEMUA PROJECT (Admin): project yang dihapus, dan isi Trash tiap project yang masih dipakai
import { useCallback, useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import TrashTable from './TrashTable.jsx'

export default function AllTrashPage() {
  const { t } = usePrefs()
  const { load: loadProjects } = useProjects()
  const { sError, runLoad } = useAction()
  const [aItems, setItems] = useState(null)
  const load = useCallback(async () => setItems(await apiFetch('/trash')), [])
  useEffect(() => {
    runLoad(load)
  }, [load, runLoad])
  return (
    <main className="page">
      <div>
        <h1 className="page-title">Trash</h1>
        <p className="text-muted">{t('trHintAll')}</p>
      </div>
      <Notice>{sError}</Notice>
      {!aItems && !sError && <p className="text-muted">{t('loading')}</p>}
      {aItems && <TrashTable aItems={aItems} bAll canPurge sName="alltrash" onChanged={() => Promise.all([load(), loadProjects()])} />}
    </main>
  )
}
