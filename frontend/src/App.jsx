import { lazy, Suspense } from 'react'
// =========================
// ROUTING UTAMA
// Kode project ada di alamat (/p/MYF), jadi tiap tab browser jelas sedang bekerja di project mana.
// =========================
import { Navigate, Route, Routes } from 'react-router-dom'
import BackupsPage from './features/backup/BackupsPage.jsx'
import RegisterPage from './features/auth/RegisterPage.jsx'
import ResetPage from './features/auth/ResetPage.jsx'
import GuestLayout, { GuestHome } from './features/guest/GuestLayout.jsx'
import RiskPage from './features/logs/RiskPage.jsx'
import MasterPage from './features/master/MasterPage.jsx'
import NotifyPage from './features/notify/NotifyPage.jsx'
import HistoryPage from './features/projects/HistoryPage.jsx'
import ProjectLayout from './features/projects/ProjectLayout.jsx'
import ProjectPage from './features/projects/ProjectPage.jsx'
import PropertiesPage from './features/projects/PropertiesPage.jsx'
import ProjectsPage from './features/projects/ProjectsPage.jsx'
import RecordPage from './features/records/RecordPage.jsx'
import AllTrashPage from './features/trash/AllTrashPage.jsx'
import TrashPage from './features/trash/TrashPage.jsx'
import UsagePage from './features/usage/UsagePage.jsx'
import UsersPage from './features/users/UsersPage.jsx'
import AppLayout from './shared/AppLayout.jsx'
import ScrollMemory from './shared/scrollMemory.js'
import RequireAuth, { RequireAdmin } from './shared/RequireAuth.jsx'

// Dimuat saat dibuka saja, supaya halaman lain tetap ringan
const TimelinePage = lazy(() => import('./features/plan/TimelinePage.jsx'))
const ReportPage = lazy(() => import('./features/report/ReportPage.jsx'))

export default function App() {
  return (
    <>
      <ScrollMemory />
      <Routes>
        <Route path="/register/:sKey" element={<RegisterPage />} />
        <Route path="/reset/:sKey" element={<ResetPage />} />
        <Route path="/g/:sLink" element={<GuestLayout />}>
          <Route index element={<GuestHome />} />
          <Route path="log/:sLog" element={<RecordPage />} />
        </Route>
        <Route element={<RequireAuth />}>
          <Route element={<AppLayout />}>
            <Route path="/" element={<ProjectsPage />} />
            <Route path="/p/:sCode" element={<ProjectLayout />}>
              <Route index element={<ProjectPage />} />
              <Route path="timeline" element={<Suspense fallback={null}><TimelinePage /></Suspense>} />
              <Route path="report" element={<Suspense fallback={null}><ReportPage /></Suspense>} />
              <Route path="risk" element={<RiskPage />} />
              <Route path="log/:sLog" element={<RecordPage />} />
              <Route path="master" element={<MasterPage />} />
              <Route path="history" element={<HistoryPage />} />
              <Route path="trash" element={<TrashPage />} />
              <Route path="properties/:sTab?" element={<PropertiesPage />} />
            </Route>
            <Route path="/notifications" element={<NotifyPage />} />
            <Route element={<RequireAdmin />}>
              <Route path="/users" element={<UsersPage />} />
              <Route path="/trash" element={<AllTrashPage />} />
              <Route path="/backups" element={<BackupsPage />} />
              <Route path="/usage" element={<UsagePage />} />
            </Route>
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  )
}
