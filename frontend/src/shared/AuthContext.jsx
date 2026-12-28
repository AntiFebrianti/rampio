// =========================
// STATUS MASUK. State: ACTIVE | OUT | ERROR (server tidak terjangkau)
// =========================
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { apiFetch, apiPost, onUnauthorized } from './api.service.js'
import { idleFor, nIDLE, nWARN } from './idle.js'
import { usePrefs } from './PrefsContext.jsx'
import { clearSticky, stickyFor } from './sticky.js'

const AuthContext = createContext(null)

// Halaman client punya sesinya sendiri, jadi ingatannya tidak ikut dihapus
const forget = () => !location.pathname.startsWith('/g/') && clearSticky()

export function AuthProvider({ children }) {
  const { applyPrefs } = usePrefs()
  const [vAuth, setAuth] = useState(null) // null = sedang dicek

  const apply = useCallback(
    (pData) => {
      if (pData.State === 'ACTIVE') {
        stickyFor(pData.User.UserId)
        applyPrefs({ theme: pData.User.Theme, lang: pData.User.Lang })
      } else forget()
      setAuth(pData)
    },
    [applyPrefs],
  )

  const refresh = useCallback(async () => {
    try {
      apply(await apiFetch('/auth/status'))
    } catch {
      setAuth({ State: 'ERROR' })
    }
  }, [apply])

  useEffect(() => {
    refresh()
    // Sesi habis atau akses dicabut
    onUnauthorized(() => {
      forget()
      setAuth((v) => (v?.State === 'OUT' ? v : { State: 'OUT', Idle: idleFor() > nIDLE - nWARN }))
    })
    return () => onUnauthorized(null)
  }, [refresh])

  const logout = useCallback(async () => {
    await apiPost('/auth/logout')
    forget()
    setAuth({ State: 'OUT' })
  }, [])

  // Tidak dipakai terlalu lama: keluar, dan halaman masuk menjelaskan sebabnya
  const expire = useCallback(() => {
    forget()
    setAuth({ State: 'OUT', Idle: true })
    apiPost('/auth/logout').catch(() => {})
  }, [])

  const vValue = useMemo(
    () => ({ vAuth, vUser: vAuth?.User, bAdmin: vAuth?.User?.Role === 'ADMIN', apply, refresh, logout, expire }),
    [vAuth, apply, refresh, logout, expire],
  )
  return <AuthContext.Provider value={vValue}>{children}</AuthContext.Provider>
}

// Halaman client memakai komponen yang sama, dengan identitas tamu sebagai "user"-nya
export function ActAs({ vUser, children }) {
  const vValue = useMemo(() => ({ vAuth: null, vUser, bAdmin: false }), [vUser])
  return <AuthContext.Provider value={vValue}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react/only-export-components
export function useAuth() {
  return useContext(AuthContext)
}
