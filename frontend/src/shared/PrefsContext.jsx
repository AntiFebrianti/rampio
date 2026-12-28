// =========================
// BAHASA & TEMA
// Keputusan Rampio: pertama kali membuka website selalu Bahasa Inggris, tidak mengikuti bahasa HP seperti standar AntiasTech. Setelah itu mengikuti pilihan di browser, dan setelah login pilihan akun.
// =========================
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useState } from 'react'
import en from '../i18n/en.js'
import id from '../i18n/id.js'
import { setApiLang } from './api.service.js'
import { readLocal, savedLang, saveLang, writeLocal } from './storage.js'

const vDICT = { ID: id, EN: en }
const PrefsContext = createContext(null)

export function PrefsProvider({ children }) {
  const [sLang, setLang] = useState(savedLang)
  const [sTheme, setTheme] = useState(readLocal('DFM_THEME') === 'DARK' ? 'DARK' : 'LIGHT')
  setApiLang(sLang)

  useEffect(() => {
    document.documentElement.lang = sLang.toLowerCase()
  }, [sLang])

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = sTheme.toLowerCase()
    writeLocal('DFM_THEME', sTheme)
  }, [sTheme])

  const applyPrefs = useCallback((pPrefs) => {
    setTheme(pPrefs.theme)
    setLang(pPrefs.lang)
    saveLang(pPrefs.lang)
  }, [])

  const t = useCallback(
    (pKey, pArgs) => {
      let sText = vDICT[sLang][pKey] ?? pKey
      for (const [sName, vValue] of Object.entries(pArgs ?? {})) sText = sText.replace(`{${sName}}`, () => vValue)
      return sText
    },
    [sLang],
  )

  const vValue = useMemo(() => ({ t, sLang, sTheme, applyPrefs }), [t, sLang, sTheme, applyPrefs])
  return <PrefsContext.Provider value={vValue}>{children}</PrefsContext.Provider>
}

// eslint-disable-next-line react/only-export-components
export function usePrefs() {
  return useContext(PrefsContext)
}
