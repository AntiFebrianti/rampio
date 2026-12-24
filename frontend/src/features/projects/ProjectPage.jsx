// =========================
// OVERVIEW: keadaan semua log di project ini. Pengaturannya ada di Properties, riwayatnya di History.
// =========================
import { useEffect } from 'react'
import { useOutletContext } from 'react-router-dom'
import { apiDownload } from '../../shared/api.service.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import BackupNotice from '../files/BackupNotice.jsx'
import LogCards from '../logs/LogCards.jsx'

export default function ProjectPage() {
  const { t } = usePrefs()
  const { vProject, aLogs, loadLogs } = useOutletContext()
  const { bBusy, sError, run } = useAction()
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
      {vProject.Access === 'MANAGE' && <BackupNotice vProject={vProject} />}
      {aLogs && <LogCards aLogs={aLogs} sCode={vProject.Code} />}
    </main>
  )
}
