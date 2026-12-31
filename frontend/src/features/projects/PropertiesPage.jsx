// =========================
// PROPERTIES: semua pengaturan satu project (Admin & Manage), satu halaman per bagian
// =========================
import { useEffect } from 'react'
import { Navigate, NavLink, useOutletContext, useParams } from 'react-router-dom'
import { useAuth } from '../../shared/AuthContext.jsx'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { readSticky, writeSticky } from '../../shared/sticky.js'
import BackupPanel from '../backup/BackupPanel.jsx'
import PictureBackup from '../files/PictureBackup.jsx'
import ClientLinks from '../guest/ClientLinks.jsx'
import ReportSettings from '../report/ReportSettings.jsx'
import DeleteProject from './DeleteProject.jsx'
import ProjectColor from './ProjectColor.jsx'
import ProjectSettings from './ProjectSettings.jsx'

function General({ vProject }) {
  const { bAdmin } = useAuth()
  return (
    <div className="grid gap-5">
      <ProjectSettings vProject={vProject} />
      {bAdmin && <DeleteProject vProject={vProject} />}
    </div>
  )
}

const vTABS = {
  general: { sName: 'General', sIcon: 'gear', View: General },
  appearance: { sName: 'Appearance', sIcon: 'palette', View: ({ vProject }) => <ProjectColor key={vProject.Color} vProject={vProject} /> },
  report: { sName: 'Report', sIcon: 'report', View: ReportSettings },
  links: { sName: 'Client links', sIcon: 'link', View: ClientLinks },
  backups: { sName: 'Backup', sIcon: 'layers', View: BackupPanel },
  backup: { sName: 'Picture backup', sIcon: 'image', View: PictureBackup },
}

export default function PropertiesPage() {
  const { t } = usePrefs()
  const { sTab: sAsked } = useParams()
  const { vProject, aLogs, aAllLogs } = useOutletContext()
  // Dibuka lewat menu tanpa bagian tertentu: bagian yang terakhir dilihat
  const sKey = `/p/${vProject.Code}|properties`
  const sTab = sAsked ?? readSticky(sKey, 'general')
  const vTab = vTABS[sTab]
  useEffect(() => {
    if (vTABS[sTab]) writeSticky(sKey, sTab)
  }, [sKey, sTab])
  if (vProject.Access !== 'MANAGE' || !vTab) return <Navigate to={`/p/${vProject.Code}`} replace />
  return (
    <main className="page">
      <div>
        <h1 className="page-title">Properties</h1>
        <p className="text-muted wrap-anywhere">{t('propertiesHint', { name: vProject.Name })}</p>
      </div>
      <div className="props">
        <nav className="props-menu" aria-label="Properties">
          {Object.entries(vTABS).map(([s, v]) => (
            <NavLink key={s} to={`/p/${vProject.Code}/properties/${s}`} className={s === sTab ? 'active' : undefined}>
              <Icon sName={v.sIcon} />
              {v.sName}
            </NavLink>
          ))}
        </nav>
        <div className="min-w-0">{aLogs ? <vTab.View vProject={vProject} aLogs={sTab === 'backup' ? aAllLogs : aLogs} /> : <p className="text-muted">{t('loading')}</p>}</div>
      </div>
    </main>
  )
}
