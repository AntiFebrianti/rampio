// =========================
// NOTIFIKASI PROSES, selalu di kanan atas. sKind: ok (hijau) | error (merah) | warn (kuning).
// Yang gagal dan peringatan tampil lebih lama dan bisa ditutup. Pertanyaan konfirmasi tetap di tengah layar (Modal.jsx).
// =========================
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import Icon from './Icon.jsx'
import { usePrefs } from './PrefsContext.jsx'

const ToastContext = createContext(() => {})
const vICON = { ok: 'check', error: 'warning', warn: 'warning' }
const nMAX = 3 // yang paling lama digeser oleh yang baru
let iLast = 0

export function ToastProvider({ vExtra, children }) {
  const { t } = usePrefs()
  const [aToasts, setToasts] = useState([])
  const drop = useCallback((iToast) => setToasts((a) => a.filter((v) => v.iToast !== iToast)), [])
  const show = useCallback(
    (sText, sKind = 'ok') => {
      const iToast = ++iLast
      setToasts((a) => [...a.filter((v) => v.sText !== sText), { iToast, sText, sKind }].slice(-nMAX))
      setTimeout(() => drop(iToast), sKind === 'ok' ? 4000 : 10_000)
    },
    [drop],
  )
  // Browser memotong tempelan yang melewati batas tanpa memberi tahu, jadi bagian akhirnya hilang diam-diam
  useEffect(() => {
    const paste = ({ target: v, clipboardData }) => {
      const nMax = v?.maxLength ?? -1
      const nRoom = nMax - (v?.value?.length ?? 0) + ((v?.selectionEnd ?? 0) - (v?.selectionStart ?? 0))
      if (nMax > 0 && (clipboardData?.getData('text') ?? '').length > nRoom) show(t('pasteCut', { n: nMax }), 'warn')
    }
    document.addEventListener('paste', paste)
    return () => document.removeEventListener('paste', paste)
  }, [show, t])
  return (
    <ToastContext.Provider value={show}>
      {children}
      <div className="toasts">
        {vExtra}
        <div role="status" className="toast-list">
          {aToasts.map((v) => (
            <div key={v.iToast} className={`toast toast-${v.sKind}`}>
              <Icon sName={vICON[v.sKind]} />
              <p>{v.sText}</p>
              {v.sKind !== 'ok' && (
                <button type="button" aria-label={t('close')} onClick={() => drop(v.iToast)}>
                  <Icon sName="close" />
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </ToastContext.Provider>
  )
}

// eslint-disable-next-line react/only-export-components
export function useToast() {
  return useContext(ToastContext)
}
