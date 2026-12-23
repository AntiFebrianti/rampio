// =========================
// TOMBOL BAHASA & TEMA. Setelah login, pilihannya disimpan ke akun.
// =========================
import { apiPut } from './api.service.js'
import { useAuth } from './AuthContext.jsx'
import { usePrefs } from './PrefsContext.jsx'
import { IconButton } from './ui.jsx'

export default function Toggles() {
  const { t, sLang, sTheme, applyPrefs } = usePrefs()
  const { vAuth } = useAuth()

  function change(pPrefs) {
    const vNew = { theme: sTheme, lang: sLang, ...pPrefs }
    applyPrefs(vNew)
    // Gagal menyimpan tidak mengganggu: pilihan tetap berlaku di browser ini
    if (vAuth?.State === 'ACTIVE') apiPut('/auth/prefs', vNew).catch(() => {})
  }

  return (
    <>
      <div className="segmented" role="group" aria-label={t('language')}>
        {['ID', 'EN'].map((s) => (
          <button key={s} type="button" aria-pressed={sLang === s} onClick={() => change({ lang: s })}>
            {s}
          </button>
        ))}
      </div>
      <IconButton sIcon={sTheme === 'DARK' ? 'sun' : 'moon'} sLabel={t('theme')} onClick={() => change({ theme: sTheme === 'DARK' ? 'LIGHT' : 'DARK' })} />
    </>
  )
}
