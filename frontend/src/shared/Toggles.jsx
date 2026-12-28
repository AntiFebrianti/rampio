// =========================
// TOMBOL BAHASA & TEMA. Setelah login, pilihannya disimpan ke akun. Ganti bahasa memuat ulang halaman (langSwitch.js).
// =========================
import { useState } from 'react'
import { apiPut } from './api.service.js'
import { useAuth } from './AuthContext.jsx'
import { changeLang, hasTyped } from './langSwitch.js'
import Modal from './Modal.jsx'
import { usePrefs } from './PrefsContext.jsx'
import { Button, IconButton } from './ui.jsx'

export default function Toggles() {
  const { t, sLang, sTheme, applyPrefs } = usePrefs()
  const { vAuth } = useAuth()
  const bIn = vAuth?.State === 'ACTIVE'
  const [sAsk, setAsk] = useState('') // bahasa yang menunggu persetujuan, karena ada isian yang belum disimpan
  const reload = (s) => changeLang(s, bIn && { theme: sTheme })

  function pick(s) {
    if (s === sLang) return
    if (hasTyped()) setAsk(s)
    else reload(s)
  }

  function changeTheme() {
    const vNew = { theme: sTheme === 'DARK' ? 'LIGHT' : 'DARK', lang: sLang }
    applyPrefs(vNew)
    // Gagal menyimpan tidak mengganggu: pilihan tetap berlaku di browser ini
    if (bIn) apiPut('/auth/prefs', vNew).catch(() => {})
  }

  return (
    <>
      <div className="segmented" role="group" aria-label={t('language')}>
        {['ID', 'EN'].map((s) => (
          <button key={s} type="button" aria-pressed={sLang === s} onClick={() => pick(s)}>
            {s}
          </button>
        ))}
      </div>
      <IconButton sIcon={sTheme === 'DARK' ? 'sun' : 'moon'} sLabel={t('theme')} onClick={changeTheme} />
      {sAsk && (
        <Modal
          sTitle={t('langTitle')}
          onClose={() => setAsk('')}
          vFoot={
            <>
              <Button sKind="plain" onClick={() => setAsk('')}>
                {t('cancel')}
              </Button>
              <Button onClick={() => reload(sAsk)}>{t('langYes', { lang: sAsk === 'ID' ? 'Bahasa Indonesia' : 'English' })}</Button>
            </>
          }
        >
          <p>{t('langAsk')}</p>
        </Modal>
      )}
    </>
  )
}
