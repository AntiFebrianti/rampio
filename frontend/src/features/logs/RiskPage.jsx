// Pintu masuk Risk & Issue: daftarnya dibuat saat menu ini pertama kali dibuka, lalu tampil seperti log lain
import { useEffect } from 'react'
import { Navigate, useOutletContext } from 'react-router-dom'
import { apiPost } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function RiskPage() {
  const { t } = usePrefs()
  const { vProject, aAllLogs, setLogs } = useOutletContext()
  const { sError, runLoad } = useAction()
  const vRisk = aAllLogs?.find((v) => v.Type === 'RISK')
  const bMake = Boolean(aAllLogs && !vRisk && vProject.Access !== 'VIEW')
  const iProject = vProject.ProjectId
  useEffect(() => {
    if (bMake) runLoad(async () => setLogs(await apiPost(`/projects/${iProject}/logs/risk`)))
  }, [bMake, iProject, runLoad, setLogs])
  if (vRisk) return <Navigate to={`/p/${vProject.Code}/log/${vRisk.Code}`} replace />
  return (
    <main className="page">
      <h1 className="page-title">Risk &amp; Issue</h1>
      <Notice>{sError}</Notice>
      {!sError && <p className="text-muted">{t(aAllLogs && !bMake ? 'riskNone' : 'loading')}</p>}
    </main>
  )
}
