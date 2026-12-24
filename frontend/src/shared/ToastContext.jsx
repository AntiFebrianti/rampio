// Pemberitahuan singkat di kanan atas, hilang sendiri. bInfo = bukan kabar berhasil (tanpa centang hijau)
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import Icon from './Icon.jsx'

const ToastContext = createContext(() => {})

export function ToastProvider({ children }) {
  const [vToast, setToast] = useState(null)
  const iTimer = useRef(0)
  const show = useCallback((sText, bInfo = false) => {
    clearTimeout(iTimer.current)
    setToast({ sText, bInfo })
    iTimer.current = setTimeout(() => setToast(null), bInfo ? 6000 : 4000)
  }, [])
  useEffect(() => () => clearTimeout(iTimer.current), [])
  return (
    <ToastContext.Provider value={show}>
      {children}
      <div role="status">
        {vToast && (
          <p className={`toast ${vToast.bInfo ? '' : 'is-ok'}`}>
            <Icon sName={vToast.bInfo ? 'warning' : 'check'} />
            {vToast.sText}
          </p>
        )}
      </div>
    </ToastContext.Provider>
  )
}

// eslint-disable-next-line react/only-export-components
export function useToast() {
  return useContext(ToastContext)
}
