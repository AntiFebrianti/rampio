// =========================
// SEMUA HALAMAN DI DALAM SATU PROJECT (/p/KODE/...): sidebar berwarna project selalu terlihat
// =========================
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, Outlet, useParams } from 'react-router-dom'
import { apiFetch } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { colorStyle } from './color.js'
import ProjectMenu from './ProjectMenu.jsx'

export default function ProjectLayout() {
  const { t } = usePrefs()
  const { sCode } = useParams()
  const { aProjects, sError, load, put } = useProjects()
  const { sError: sOpenError, runLoad } = useAction()
  const vProject = aProjects?.find((v) => v.Code === sCode.toUpperCase())
  const iProject = vProject?.ProjectId
  const [vMaster, setMaster] = useState(null)
  const [aAllLogs, setLogs] = useState(null)
  const aLogs = useMemo(() => aAllLogs?.filter((v) => v.Type !== 'RISK') ?? null, [aAllLogs]) // Risk & Issue bukan testing, jadi hanya tampil di menunya sendiri
  const loadLogs = useCallback(async () => setLogs(await apiFetch(`/projects/${iProject}/logs`)), [iProject])
  const loadMaster = useCallback(async () => setMaster(await apiFetch(`/projects/${iProject}/master`)), [iProject])

  // Membuka project: server mengecek akses dan merapikan riwayat yang sudah lewat waktunya. Log dan Master dimuat sekali untuk semua menu.
  useEffect(() => {
    setMaster(null)
    setLogs(null)
    if (!iProject) return
    runLoad(async () => {
      // Dipasang begitu tiba, tidak menunggu log dan Master: kalau terlambat, bisa menimpa nama atau warna yang baru saja disimpan
      await Promise.all([apiFetch(`/projects/${iProject}`).then(put), loadLogs(), loadMaster()])
    })
  }, [iProject, put, runLoad, loadMaster, loadLogs])

  if (!aProjects)
    return (
      <main className="page justify-items-start">
        {sError ? <Notice>{sError}</Notice> : <p className="text-muted">{t('loading')}</p>}
        {sError && <Button onClick={load}>{t('retry')}</Button>}
      </main>
    )
  if (!vProject || sOpenError)
    return (
      <main className="page justify-items-start">
        <div>
          <h1 className="page-title">{t('projectMissing')}</h1>
          <p className="text-muted">{sOpenError || t('projectMissingHint')}</p>
        </div>
        <Link to="/" className="btn btn-primary">
          {t('chooseProject')}
        </Link>
      </main>
    )
  return (
    <div className="project-shell" style={colorStyle(vProject.Color)}>
      <ProjectMenu vProject={vProject} aLogs={aLogs} vRisk={aAllLogs?.find((v) => v.Type === 'RISK')} setLogs={setLogs} />
      <div className="min-w-0 flex-1">
        <Outlet key={iProject} context={{ vProject, vMaster, setMaster, loadMaster, aLogs, aAllLogs, setLogs, loadLogs }} />
      </div>
    </div>
  )
}
