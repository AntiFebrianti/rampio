// =========================
// PROJECTS: halaman pertama setelah masuk. Project harus dipilih sebelum menu lain bisa dibuka.
// =========================
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../shared/AuthContext.jsx'
import { formatDate } from '../../shared/format.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import { colorStyle } from './color.js'
import DatabaseNotice from './DatabaseNotice.jsx'
import NewProjectDialog from './NewProjectDialog.jsx'
import Trash from './Trash.jsx'

export default function ProjectsPage() {
  const { t } = usePrefs()
  const { bAdmin } = useAuth()
  const { aProjects, sError, load } = useProjects()
  const navigate = useNavigate()
  const [bNew, setNew] = useState(false)
  const bEmpty = aProjects?.length === 0

  return (
    <main className="page">
      <div className="page-head">
        <div className="min-w-0">
          <h1 className="page-title">{t(bEmpty ? 'noProjects' : 'chooseProject')}</h1>
          <p className="text-muted">{t(!bEmpty ? 'chooseHint' : bAdmin ? 'noProjectsAdmin' : 'noProjectsMember')}</p>
        </div>
        {bAdmin && (
          <div className="page-actions">
            <Trash />
          </div>
        )}
      </div>
      {bAdmin && <DatabaseNotice />}
      {sError && (
        <div className="flex flex-wrap items-center gap-3">
          <Notice>{sError}</Notice>
          <Button sKind="plain" onClick={load}>
            {t('retry')}
          </Button>
        </div>
      )}
      {!aProjects && !sError && <p className="text-muted">{t('loading')}</p>}
      {aProjects && (
        <div className="project-grid">
          {aProjects.map((v) => (
            <button key={v.ProjectId} type="button" className="project-card" style={colorStyle(v.Color)} onClick={() => navigate(`/p/${v.Code}`)}>
              <span className="project-card-head">
                <b>{v.Code}</b>
              </span>
              <span className="project-card-name">{v.Name}</span>
              <span className="text-muted">{t('lastUsed', { date: formatDate(v.LastUsed) })}</span>
            </button>
          ))}
          {bAdmin && (
            <button type="button" className="project-new" onClick={() => setNew(true)}>
              <Icon sName="plus" />
              {t('newProject')}
            </button>
          )}
        </div>
      )}
      {bNew && <NewProjectDialog onClose={() => setNew(false)} />}
    </main>
  )
}
