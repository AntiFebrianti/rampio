// =========================
// KERANGKA SETELAH MASUK: navbar + isi halaman. Menu di dalam project ada di features/projects/ProjectMenu.jsx
// =========================
import { useState } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import AccountDialog from '../features/auth/AccountDialog.jsx'
import { initials } from '../features/users/access.js'
import { useAuth } from './AuthContext.jsx'
import { sNAME } from './brand.js'
import IdleGuard from './IdleGuard.jsx'
import Logo from './Logo.jsx'
import Menu from './Menu.jsx'
import { usePrefs } from './PrefsContext.jsx'
import { ProjectsProvider } from './ProjectsContext.jsx'
import Toggles from './Toggles.jsx'

export default function AppLayout() {
  const { t } = usePrefs()
  const { vUser, bAdmin, logout } = useAuth()
  const [sAccount, setAccount] = useState('') // PROFILE | PASSWORD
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
          <Menu
            sAvatar={initials(vUser.DisplayName)}
            sLabel={t('account')}
            vHead={
              <>
                <b>{vUser.DisplayName}</b>
                <br />
                <span className="text-muted">{vUser.Email}</span>
              </>
            }
            aItems={[
              { sIcon: 'user-check', sText: t('profile'), onClick: () => setAccount('PROFILE') },
              { sIcon: 'lock', sText: t('changePassword'), onClick: () => setAccount('PASSWORD') },
              { sIcon: 'logout', sText: t('signOut'), onClick: () => logout().catch(() => {}) },
            ]}
          />
        </div>
      </header>
      <Outlet />
      <IdleGuard />
      {sAccount && <AccountDialog sStart={sAccount} onClose={() => setAccount('')} />}
    </ProjectsProvider>
  )
}
