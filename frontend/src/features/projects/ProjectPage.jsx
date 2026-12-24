// =========================
// RINGKASAN PROJECT: semua log, pengaturan, dan riwayat terbaru
// =========================
import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { apiDownload } from '../../shared/api.service.js'
import EditHistory from '../../shared/EditHistory.jsx'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import PictureBackup from '../files/PictureBackup.jsx'
import ClientLinks from '../guest/ClientLinks.jsx'
import LogCards from '../logs/LogCards.jsx'
import ProjectColor from './ProjectColor.jsx'
import ProjectSettings from './ProjectSettings.jsx'

export default function ProjectPage() {
  const { t } = usePrefs()
  const { vProject, aLogs, loadLogs } = useOutletContext()
  const { bBusy, sError, run } = useAction()
  const [nVersion, setVersion] = useState(0)
  useEffect(() => {
    loadLogs().catch(() => {})
  }, [loadLogs])

  return (
    <main className="page">
      <div className="page-head">
        <h1 className="page-title">{vProject.Name}</h1>
        {aLogs?.some((v) => v.Total > 0) && (
          <Button sKind="plain" className="ml-auto" bBusy={bBusy} onClick={() => run(() => apiDownload(`/projects/${vProject.ProjectId}/export`))}>
            <Icon sName="download" />
            {t('exportProject')}
          </Button>
        )}
      </div>
      <Notice>{sError}</Notice>
      {aLogs && <LogCards aLogs={aLogs} sCode={vProject.Code} />}
      {aLogs && vProject.Access === 'MANAGE' && <ClientLinks key={`links${vProject.ProjectId}`} vProject={vProject} aLogs={aLogs} />}
      {aLogs && vProject.Access === 'MANAGE' && <PictureBackup key={vProject.ProjectId} vProject={vProject} aLogs={aLogs} />}
      <div className="project-columns">
        <div className="grid gap-4">
          <ProjectSettings vProject={vProject} onSaved={() => setVersion((n) => n + 1)} />
          {vProject.Access === 'MANAGE' && <ProjectColor key={vProject.Color} vProject={vProject} onSaved={() => setVersion((n) => n + 1)} />}
        </div>
        <section className="card">
          <div className="p-5 pb-3">
            <h2 className="text-lg font-bold">{t('history')}</h2>
            <p className="text-muted">{t('historyHint')}</p>
          </div>
          <EditHistory iProject={vProject.ProjectId} key={nVersion} />
        </section>
      </div>
    </main>
  )
}
