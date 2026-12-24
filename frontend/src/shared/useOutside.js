// Menutup menu atau jendela kecil dengan klik di luarnya, atau Esc
import { useEffect } from 'react'

export default function useOutside(vBox, bOpen, onClose) {
  useEffect(() => {
    if (!bOpen) return
    const outside = (e) => !vBox.current?.contains(e.target) && onClose()
    const key = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('pointerdown', outside)
    document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('pointerdown', outside)
      document.removeEventListener('keydown', key)
    }
  }, [vBox, bOpen, onClose])
}
