import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './styles/index.css'
import App from './App.jsx'
import Outbox from './features/files/Outbox.jsx'
import { AuthProvider } from './shared/AuthContext.jsx'
import ErrorBoundary from './shared/ErrorBoundary.jsx'
import { PrefsProvider } from './shared/PrefsContext.jsx'
import { reloadOnce } from './shared/staleBuild.js'
import { ToastProvider } from './shared/ToastContext.jsx'

// Vite: file JS versi lama gagal dimuat setelah deploy ulang -> muat ulang sekali (bukan layar putih)
window.addEventListener('vite:preloadError', (e) => {
  if (reloadOnce()) e.preventDefault()
})

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ErrorBoundary>
      <BrowserRouter>
        <PrefsProvider>
          <AuthProvider>
            <ToastProvider vExtra={<Outbox />}>
              <App />
            </ToastProvider>
          </AuthProvider>
        </PrefsProvider>
      </BrowserRouter>
    </ErrorBoundary>
  </StrictMode>,
)
