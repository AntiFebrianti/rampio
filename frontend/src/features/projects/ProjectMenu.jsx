// =========================
// SIDEBAR PROJECT: pilihan project, Overview, lalu menu per kelompok: Planning, Testing (bisa dilipat), dan Project.
// Desktop: bisa diciutkan menjadi kolom sempit berisi kode, supaya tabel lebih lebar. HP: laci dari kiri.
// Warna project selalu terlihat, jadi data tidak salah masuk ke project lain.
// =========================
import { useEffect, useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import StudioBadge from '../../shared/StudioBadge.jsx'
import { readLocal, writeLocal } from '../../shared/storage.js'
import { IconButton } from '../../shared/ui.jsx'
import useMobile from '../../shared/useMobile.js'
import { logStats } from '../logs/logStats.js'
import { vLOG_LOOK } from '../logs/logTypes.js'
import NewLogDialog from '../logs/NewLogDialog.jsx'
import ProjectPicker from './ProjectPicker.jsx'

const sSLIM = 'DFM_SIDE_SLIM'
const sFOLD = 'DFM_SIDE_FOLD'

const vPAGES = { timeline: 'Timeline', report: 'Report', risk: 'Risk & Issue', master: 'Master', history: 'History', trash: 'Trash', properties: 'Properties' }

// Saklar yang diingat di browser ini
function useSwitch(pKey) {
  const [bOn, setOn] = useState(() => readLocal(pKey) === 'Y')
  function toggle() {
    writeLocal(pKey, bOn ? 'N' : 'Y')
    setOn(!bOn)
  }
  return [bOn, toggle]
}

export default function ProjectMenu({ vProject, aLogs, vRisk, setLogs }) {
  const { t } = usePrefs()
  const { aProjects } = useProjects()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const bMobile = useMobile()
  const [bSlimSaved, toggleSlim] = useSwitch(sSLIM)
  const [bFold, toggleFold] = useSwitch(sFOLD)
  const [bDrawer, setDrawer] = useState(false)
  const [bNew, setNew] = useState(false)
  const sBase = `/p/${vProject.Code}`
  const bSlim = bSlimSaved && !bMobile
  const vNow = aLogs?.find((v) => pathname === `${sBase}/log/${v.Code}`)
  const sPage = vNow?.Name ?? (vRisk && pathname === `${sBase}/log/${vRisk.Code}` ? vRisk.Name : undefined) ?? vPAGES[pathname.slice(sBase.length + 1).split('/')[0]] ?? 'Overview'

  // Laci HP: tertutup setelah memilih menu atau menekan Esc
  useEffect(() => {
    if (!bDrawer) return
    const key = (e) => e.key === 'Escape' && setDrawer(false)
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [bDrawer])

  const item = (sTo, sIcon, sName, sShort, nBadge) => (
    <NavLink key={sTo} to={sTo} end={sTo === sBase} onClick={() => setDrawer(false)} title={bSlim ? sName : undefined} aria-label={bSlim ? sName : undefined}>
      {bSlim && sShort ? <span className="side-short">{sShort}</span> : <Icon sName={sIcon} />}
      {!bSlim && <span className="min-w-0 flex-1 truncate">{sName}</span>}
      {!bSlim && nBadge > 0 && (
        <span className="side-badge" title={t('badgeHint', { n: nBadge })}>
          {nBadge}
        </span>
      )}
    </NavLink>
  )

  // Log yang sedang dibuka tetap terlihat walaupun bagiannya dilipat
  const aShown = bFold && !bSlim ? (aLogs ?? []).filter((v) => v === vNow) : (aLogs ?? [])

  return (
    <>
      <div className="side-top">
        <IconButton sIcon="menu" sLabel={t('menu')} aria-expanded={bDrawer} onClick={() => setDrawer(true)} />
        <span className="project-code">{vProject.Code}</span>
        <b className="min-w-0 truncate">{sPage}</b>
      </div>
      {bDrawer && <div className="side-back" onClick={() => setDrawer(false)} />}
      <aside className={`side ${bSlim ? 'is-slim' : ''} ${bDrawer ? 'is-open' : ''}`}>
        <div className="side-head">
          <span className="project-code" title={vProject.Name}>
            {vProject.Code}
          </span>
          {!bSlim && <span className="min-w-0 flex-1 text-[13px] text-muted">{vProject.Access === 'VIEW' ? t('viewOnly') : t('workingIn')}</span>}
          {bMobile ? <IconButton sIcon="close" sLabel={t('close')} onClick={() => setDrawer(false)} /> : <IconButton sIcon="panel" sLabel={t(bSlim ? 'sideWide' : 'sideSlim')} onClick={toggleSlim} />}
        </div>
        {!bSlim && (
          <ProjectPicker vProject={vProject} aProjects={aProjects ?? []} onPick={(v) => {
              setDrawer(false)
              navigate(`/p/${v.Code}`)
            }} />
        )}
        <nav className="side-menu" aria-label={vProject.Name}>
          {item(sBase, 'overview', 'Overview')}
          {bSlim ? <hr /> : <p className="side-title">Planning</p>}
          {item(`${sBase}/timeline`, 'calendar', 'Timeline')}
          {item(vRisk ? `${sBase}/log/${vRisk.Code}` : `${sBase}/risk`, 'warning', vRisk?.Name ?? 'Risk & Issue', undefined, vRisk ? logStats(vRisk).nProblem : 0)}
          {item(`${sBase}/report`, 'report', 'Report')}
          {bSlim ? (
            <hr />
          ) : (
            <button type="button" className="side-section" aria-expanded={!bFold} onClick={toggleFold}>
              <Icon sName="down" />
              Testing
              <span>{aLogs?.length ?? ''}</span>
            </button>
          )}
          {aShown.map((v) => {
            const vStats = logStats(v)
            return item(`${sBase}/log/${v.Code}`, vLOG_LOOK[v.Type].sIcon, v.Name, v.Code, vStats.nProblem + vStats.nWaiting)
          })}
          {vProject.Access === 'MANAGE' && aLogs && (!bFold || bSlim) && (
            <button type="button" className="side-new" title={t('newLog')} aria-label={t('newLog')} onClick={() => {
                setDrawer(false)
                setNew(true)
              }}>
              <Icon sName="plus" />
              {!bSlim && t('newLog')}
            </button>
          )}
          {bSlim ? <hr /> : <p className="side-title">Project</p>}
          {item(`${sBase}/master`, 'layers', 'Master')}
          {item(`${sBase}/history`, 'clock', 'History')}
          {vProject.Access !== 'VIEW' && item(`${sBase}/trash`, 'trash', 'Trash')}
          {vProject.Access === 'MANAGE' && item(`${sBase}/properties`, 'gear', 'Properties')}
        </nav>
        {!bMobile && <StudioBadge bMark={bSlim} className="studio-side" />}
      </aside>
      {bNew && <NewLogDialog vProject={vProject} aLogs={aLogs} onSaved={setLogs} onClose={() => setNew(false)} />}
    </>
  )
}
