// Kerangka halaman masuk & daftar
import Logo from './Logo.jsx'
import StudioBadge from './StudioBadge.jsx'
import Toggles from './Toggles.jsx'

export default function AuthLayout({ sTitle, children }) {
  return (
    <main className="auth">
      <Logo className="auth-logo" />
      <div className="auth-card">
        <h1 className="auth-title">{sTitle}</h1>
        {children}
      </div>
      <div className="flex gap-2">
        <Toggles />
      </div>
      <StudioBadge bFull />
    </main>
  )
}
