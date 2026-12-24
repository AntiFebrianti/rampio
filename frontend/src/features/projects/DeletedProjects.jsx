// Project yang sudah dihapus (Admin), di bawah daftar project. Bisa dipulihkan lengkap dengan isinya.
import { useEffect, useState } from 'react'
import { apiFetch, apiPost } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function DeletedProjects() {
  const { t } = usePrefs()
  const { load } = useProjects()
  const toast = useToast()
  const { bBusy, run } = useAction()
  const [aGone, setGone] = useState([])
  useEffect(() => {
    apiFetch('/projects/deleted/list').then(setGone, () => {})
  }, [])
  if (!aGone.length) return null

  const restore = (v) =>
    run(async () => {
      await apiPost(`/projects/deleted/${v.ProjectId}/restore`)
      setGone((a) => a.filter((x) => x !== v))
      toast(t('projectRestored', { name: v.Name }))
      await load()
    })
  return (
    <details className="card project-gone">
      <summary>{t('deletedProjects', { n: aGone.length })}</summary>
      <ul>
        {aGone.map((v) => (
          <li key={v.ProjectId}>
            <span className="min-w-0 flex-1">
              <b>{v.Code}</b> {v.Name}
              {v.DeletedAt && <small>{t('deletedBy', { name: v.DeletedBy, date: formatDateTime(v.DeletedAt) })}</small>}
            </span>
            <Button bSmall sKind="plain" disabled={bBusy} onClick={() => restore(v)}>
              {t('restore')}
            </Button>
          </li>
        ))}
      </ul>
      <p className="text-muted">{t('deletedHint')}</p>
    </details>
  )
}
