// =========================
// DROPDOWN YANG BISA DIKETIK. Daftarnya membuka ke atas bila ruang di bawah tidak cukup, dan tidak terpotong tabel.
// bMulti  : beberapa nilai, disimpan sebagai 'Budi, Sari'
// bStrict : hanya boleh memilih dari daftar. Selain itu nilai baru otomatis masuk Master saat disimpan.
// vNotes  : keterangan tambahan per pilihan { nilai: teks }, ikut dicari
// =========================
import { useCallback, useId, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import Icon from './Icon.jsx'
import { usePrefs } from './PrefsContext.jsx'

const nHEIGHT = 230
const splitNames = (s) => s.split(',').map((x) => x.trim()).filter(Boolean)

export default function Combo({ sValue, onChange, aOptions, vNotes, bMulti, bStrict, className = '', onKeyDown, onBlur, ...vProps }) {
  const { t } = usePrefs()
  const sId = useId()
  const vBox = useRef(null)
  const vList = useRef(null)
  const [bOpen, setOpen] = useState(false)
  const [sTyped, setTyped] = useState(null) // null = belum mengetik: semua pilihan ditampilkan
  const [iActive, setActive] = useState(-1)
  const [vPlace, setPlace] = useState(null)
  const aPicked = bMulti ? splitNames(sValue) : []
  const bChips = bMulti || bStrict
  const sText = sTyped ?? (bChips ? '' : sValue)
  const sFind = (sTyped ?? '').trim().toLowerCase()
  const aShown = aOptions.filter((s) => !aPicked.includes(s) && `${s} ${vNotes?.[s] ?? ''}`.toLowerCase().includes(sFind)).slice(0, 100)
  const bNew = !bStrict && sFind && !aOptions.some((s) => s.toLowerCase() === sFind)
  const aChips = bMulti ? aPicked : bStrict && sValue ? [sValue] : []

  const place = useCallback(() => {
    const v = vBox.current?.getBoundingClientRect()
    if (!v) return
    const nBelow = window.innerHeight - v.bottom
    const bUp = nBelow < nHEIGHT && v.top > nBelow
    setPlace({ left: v.left, width: Math.max(v.width, 180), maxHeight: Math.min(nHEIGHT, (bUp ? v.top : nBelow) - 12), ...(bUp ? { bottom: window.innerHeight - v.top + 4 } : { top: v.bottom + 4 }) })
  }, [])

  useLayoutEffect(() => {
    if (!bOpen) return
    place()
    const moved = (e) => !vList.current?.contains(e.target) && place()
    window.addEventListener('scroll', moved, true)
    window.addEventListener('resize', place)
    return () => {
      window.removeEventListener('scroll', moved, true)
      window.removeEventListener('resize', place)
    }
  }, [bOpen, sValue, place])

  function pick(s) {
    const sNew = bMulti ? [...aPicked, s].join(', ') : s
    onChange(sNew)
    setTyped(null)
    setActive(-1)
    if (!bMulti) setOpen(false)
    return sNew
  }

  function remove(s) {
    onChange(aPicked.filter((x) => x !== s).join(', '))
  }

  function type(s) {
    // Koma langsung memisahkan nama
    if (bMulti && !bStrict && s.includes(',')) return s.replace(/,/g, '').trim() ? pick(s.replace(/,/g, '').trim()) : setTyped('')
    setTyped(s)
    if (!bChips) onChange(s)
    setOpen(true)
    setActive(-1)
  }

  function key(e) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      setOpen(true)
      return setActive(Math.max(0, Math.min(aShown.length - 1, iActive + (e.key === 'ArrowDown' ? 1 : -1))))
    }
    if (e.key === 'Enter' && bOpen && (aShown[iActive] || (bMulti && !bStrict && sFind))) {
      e.preventDefault()
      return pick(aShown[iActive] ?? sTyped.trim())
    }
    if (e.key === 'Backspace' && !sText && aChips.length) return bMulti ? remove(aPicked.at(-1)) : onChange('')
    if (e.key === 'Escape' && bOpen && !onKeyDown) {
      e.stopPropagation()
      return setOpen(false)
    }
    return onKeyDown?.(e)
  }

  function blur() {
    setOpen(false)
    const sLeft = sTyped?.trim()
    const sFinal = bMulti && !bStrict && sLeft ? pick(sLeft) : sValue // yang sudah diketik tidak hilang
    if (bChips) setTyped(null)
    onBlur?.(sFinal)
  }

  return (
    <div ref={vBox} className={bChips ? `field-input combo-box ${vProps.disabled ? 'is-disabled' : ''} ${className}` : 'combo'}>
      {aChips.map((s) => (
        <span key={s} className="combo-chip">
          {s}
          {!vProps.disabled && (
            <button type="button" tabIndex={-1} aria-label={`${t('delete')} ${s}`} onMouseDown={(e) => e.preventDefault()} onClick={() => (bMulti ? remove(s) : onChange(''))}>
              <Icon sName="close" />
            </button>
          )}
        </span>
      ))}
      <input
        {...vProps}
        role="combobox"
        aria-expanded={bOpen}
        aria-controls={sId}
        autoComplete="off"
        placeholder={aChips.length ? '' : vProps.placeholder}
        className={bChips ? 'combo-input' : `field-input ${className}`}
        value={sText}
        onFocus={() => {
          setOpen(true)
          setTyped(null)
        }}
        onClick={() => setOpen(true)}
        onBlur={blur}
        onChange={(e) => type(e.target.value)}
        onKeyDown={key}
      />
      {bOpen && !vProps.disabled && vPlace && (aShown.length > 0 || bNew || bStrict) &&
        createPortal(
          <ul ref={vList} id={sId} role="listbox" className="combo-list" style={vPlace} onMouseDown={(e) => e.preventDefault()}>
            {aShown.map((s, i) => (
              <li key={s} role="option" aria-selected={i === iActive} onClick={() => pick(s)}>
                {vNotes ? <b>{s}</b> : s}
                {vNotes && <span className="block text-muted">{vNotes[s]}</span>}
              </li>
            ))}
            {bNew && <li className="combo-new">{t('comboNew', { name: sText.trim() })}</li>}
            {bStrict && !aShown.length && <li className="combo-new">{t('noMatch')}</li>}
          </ul>,
          document.body,
        )}
    </div>
  )
}
