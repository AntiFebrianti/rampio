// Pesan singkat di bawah layar, hilang sendiri
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'

const ToastContext = createContext(() => {})

export function ToastProvider({ children }) {
  const [sText, setText] = useState('')
  const iTimer = useRef(0)
  const show = useCallback((pText) => {
    clearTimeout(iTimer.current)
    setText(pText)
    iTimer.current = setTimeout(() => setText(''), 3500)
  }, [])
  useEffect(() => () => clearTimeout(iTimer.current), [])
  return (
    <ToastContext.Provider value={show}>
      {children}
      <div role="status">{sText && <p className="toast">{sText}</p>}</div>
    </ToastContext.Provider>
  )
}

// eslint-disable-next-line react/only-export-components
export function useToast() {
  return useContext(ToastContext)
}
