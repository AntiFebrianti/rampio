// HISTORY: semua perubahan di project ini, terbaru dulu
import { useOutletContext } from 'react-router-dom'
import EditHistory from '../../shared/EditHistory.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'

export default function HistoryPage() {
  const { t } = usePrefs()
  const { vProject } = useOutletContext()
  return (
    <main className="page">
      <div>
        <h1 className="page-title">History</h1>
        <p className="text-muted">{t('historyHint')}</p>
      </div>
      <section className="card py-1">
        <EditHistory iProject={vProject.ProjectId} nStart={10} />
      </section>
    </main>
  )
}
