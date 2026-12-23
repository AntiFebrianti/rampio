// =========================
// PENJAGA HALAMAN. Layar masuk tampil DI ALAMAT YANG SAMA, jadi link ke project tetap terbuka setelah masuk.
// Ini hanya untuk tampilan. Hak akses yang sebenarnya selalu dicek di backend (core/auth_deps.py).
// =========================
import { Navigate, Outlet } from 'react-router-dom'
import LoginPage from '../features/auth/LoginPage.jsx'
import { useAuth } from './AuthContext.jsx'
import AuthLayout from './AuthLayout.jsx'
import { sNAME } from './brand.js'
import { usePrefs } from './PrefsContext.jsx'
import { Button, Notice } from './ui.jsx'

export default function RequireAuth() {
  const { t } = usePrefs()
  const { vAuth, refresh } = useAuth()
  if (!vAuth) return <div aria-busy="true" className="min-h-dvh" />
  if (vAuth.State === 'ERROR')
    return (
      <AuthLayout sTitle={sNAME}>
        <Notice>{t('offline')}</Notice>
        <Button onClick={refresh}>{t('retry')}</Button>
      </AuthLayout>
    )
  return vAuth.State === 'ACTIVE' ? <Outlet /> : <LoginPage />
}

export function RequireAdmin() {
  const { bAdmin } = useAuth()
  return bAdmin ? <Outlet /> : <Navigate to="/" replace />
}
