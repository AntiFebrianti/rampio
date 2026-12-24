// =========================
// KERANGKA SETELAH MASUK: navbar + isi halaman. Menu di dalam project ada di features/projects/ProjectMenu.jsx
// =========================
import { useState } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import AccountDialog from '../features/auth/AccountDialog.jsx'
import { useAuth } from './AuthContext.jsx'
import { sNAME } from './brand.js'
import IdleGuard from './IdleGuard.jsx'
import Logo from './Logo.jsx'
import { usePrefs } from './PrefsContext.jsx'
import { ProjectsProvider } from './ProjectsContext.jsx'
import Toggles from './Toggles.jsx'
import { IconButton } from './ui.jsx'

export default function AppLayout() {
  const { t } = usePrefs()
  const { bAdmin, logout } = useAuth()
  const [bAccount, setAccount] = useState(false)
  return (
    <ProjectsProvider>
      <header className="navbar">
        <Link to="/" aria-label={sNAME}>
          <Logo className="navbar-logo" />
        </Link>
        <nav className="navbar-menu" aria-label={t('menu')}>
          <NavLink to="/" end>
            Projects
          </NavLink>
          {bAdmin && <NavLink to="/users">Users</NavLink>}
        </nav>
        <div className="navbar-side">
          <Toggles />
          <IconButton sIcon="gear" sLabel={t('account')} onClick={() => setAccount(true)} />
          <IconButton sIcon="logout" sLabel={t('signOut')} onClick={() => logout().catch(() => {})} />
        </div>
      </header>
      <Outlet />
      <IdleGuard />
      {bAccount && <AccountDialog onClose={() => setAccount(false)} />}
    </ProjectsProvider>
  )
}
