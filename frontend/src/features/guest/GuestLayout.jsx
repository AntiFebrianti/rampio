// =========================
// HALAMAN CLIENT (/g/nomor-kunci): masuk dengan mengetik nama (dan email untuk link orang tertentu), lalu hanya melihat log yang dibagikan.
// Memakai halaman log yang sama dengan tim. Batasannya diperiksa backend (routers/guest.py dan guest_rules.py).
// =========================
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Navigate, NavLink, Outlet, useOutletContext, useParams } from 'react-router-dom'
import { apiFetch, apiPost, onGuestOut } from '../../shared/api.service.js'
import { ActAs } from '../../shared/AuthContext.jsx'
import { sNAME as sBRAND } from '../../shared/brand.js'
import AuthLayout from '../../shared/AuthLayout.jsx'
import Icon from '../../shared/Icon.jsx'
import Logo from '../../shared/Logo.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import StudioBadge from '../../shared/StudioBadge.jsx'
import Toggles from '../../shared/Toggles.jsx'
import { Button, Field, IconButton, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { clearSticky } from '../../shared/sticky.js'
import { readLocal, writeLocal } from '../../shared/storage.js'
import { vLOG_LOOK } from '../logs/logTypes.js'
import { colorStyle } from '../projects/color.js'

const sNAME = 'DFM_GUEST_NAME'
const sEMAIL = 'DFM_GUEST_EMAIL'

function NameForm({ vLink, sPath, sKey, onJoined }) {
  const { t } = usePrefs()
  const { bBusy, sError, run } = useAction(true)
  const [sName, setName] = useState(() => vLink.Name ?? readLocal(sNAME) ?? '')
  const [sEmail, setEmail] = useState(() => (vLink.NeedEmail && readLocal(sEMAIL)) || '')
  const bEmail = !vLink.NeedEmail || /^\S+@\S+\.\S+$/.test(sEmail.trim())
  function submit(e) {
    e.preventDefault()
    run(async () => {
      const vNew = await apiPost(`${sPath}/join`, { key: sKey, name: sName, email: vLink.NeedEmail ? sEmail : '' })
      writeLocal(sNAME, vNew.Name)
      if (vLink.NeedEmail) writeLocal(sEMAIL, sEmail.trim())
      onJoined(vNew)
    })
  }
  return (
    <AuthLayout sTitle={vLink.Project}>
      <form onSubmit={submit} className="grid gap-4">
        <p className="text-muted">{t(vLink.NeedEmail ? 'guestWelcomeEmail' : 'guestWelcome', { label: vLink.Label })}</p>
        <Field sLabel={t('guestName')} sHint={t('guestNameHint')} autoComplete="name" autoFocus maxLength={40} value={sName} onChange={(e) => setName(e.target.value)} required />
        {vLink.NeedEmail && <Field sLabel={t('guestEmail')} sHint={t('guestEmailHint')} type="email" autoComplete="email" maxLength={150} value={sEmail} onChange={(e) => setEmail(e.target.value)} required />}
        <Notice>{sError}</Notice>
        <Button type="submit" bBusy={bBusy} disabled={sName.trim().length < 2 || !bEmail}>
          {t('guestEnter')}
        </Button>
      </form>
    </AuthLayout>
  )
}

export default function GuestLayout() {
  const { t } = usePrefs()
  const { sLink } = useParams()
  const [iLink, sKey] = useMemo(() => [Number(/^\d+/.exec(sLink)?.[0] ?? 0), sLink.replace(/^\d+-?/, '')], [sLink])
  const sPath = `/guest/${iLink}`
  const [vLink, setLink] = useState(null)
  const [bRename, setRename] = useState(false)
  const [vMaster, setMaster] = useState(null)
  const [aLogs, setLogs] = useState(null)
  const { sError, runLoad } = useAction()
  const iProject = vLink?.ProjectId

  const open = useCallback(() => runLoad(async () => setLink(await apiPost(`${sPath}/open`, { key: sKey }))), [runLoad, sPath, sKey])
  useEffect(() => {
    setLink(null)
    open()
    // Link dimatikan atau sesinya habis di tengah jalan
    onGuestOut(() => {
      clearSticky()
      setLink(null)
      open()
    })
    return () => onGuestOut(null)
  }, [open])

  const loadLogs = useCallback(async () => setLogs(await apiFetch(`/projects/${iProject}/logs`)), [iProject])
  const loadMaster = useCallback(async () => setMaster(await apiFetch(`/projects/${iProject}/master`)), [iProject])
  useEffect(() => {
    if (iProject) runLoad(() => Promise.all([loadLogs(), loadMaster()]))
  }, [iProject, loadLogs, loadMaster, runLoad])

  const vUser = useMemo(() => ({ UserId: -iLink, DisplayName: `${vLink?.Name} (${vLink?.Label})`, Guest: vLink?.Name }), [iLink, vLink?.Name, vLink?.Label])
  if (sError)
    return (
      <AuthLayout sTitle={sBRAND}>
        <Notice>{sError}</Notice>
        <Button sKind="plain" onClick={open}>
          {t('retry')}
        </Button>
      </AuthLayout>
    )
  if (!vLink) return <div aria-busy="true" className="min-h-dvh" />
  if (!vLink.Name || bRename)
    return (
      <NameForm
        {...{ vLink, sPath, sKey }}
        onJoined={(v) => {
          setLink(v)
          setRename(false)
        }}
      />
    )

  const vProject = { ProjectId: iProject, Code: vLink.Code, Name: vLink.Project, Color: vLink.Color, Access: vLink.Access }
  return (
    <ActAs vUser={vUser}>
      <div style={colorStyle(vLink.Color)}>
        <header className="navbar">
          <Logo className="navbar-logo guest-logo" />
          <span className="project-code">{vLink.Code}</span>
          <b className="min-w-0 truncate max-sm:hidden">{vLink.Project}</b>
          <div className="navbar-side guest-side">
            <span className="min-w-0 truncate text-muted max-md:hidden">{vUser.DisplayName}</span>
            <Toggles />
            <IconButton sIcon="edit" sLabel={t('guestRename')} onClick={() => setRename(true)} />
          </div>
        </header>
        <nav className="guest-tabs" aria-label="Log">
          {aLogs?.map((v) => (
            <NavLink key={v.Code} to={`/g/${sLink}/log/${v.Code}`}>
              <Icon sName={vLOG_LOOK[v.Type].sIcon} />
              {v.Name}
            </NavLink>
          ))}
        </nav>
        <Outlet context={{ vProject, vMaster, setMaster, loadMaster, aLogs, aAllLogs: aLogs, setLogs, loadLogs }} key={vLink.Name} />
        <StudioBadge className="studio-foot" />
      </div>
    </ActAs>
  )
}

// Alamat tanpa log: langsung ke log pertama yang dibagikan
export function GuestHome() {
  const { t } = usePrefs()
  const { aLogs } = useOutletContext()
  if (!aLogs) return <p className="page text-muted">{t('loading')}</p>
  return aLogs.length ? <Navigate to={`log/${aLogs[0].Code}`} replace /> : <p className="page text-muted">{t('logMissing')}</p>
}
