// =========================
// PINDAH PROJECT di sidebar: daftar yang bisa dicari dengan nama, kode project, atau ID kategori. Terpisah per kategori seperti halaman Projects.
// Project yang sedang dibuka selalu paling atas, bersama kategorinya. Tiap kategori menampilkan dua dulu dan bisa ditutup.
// Saat mencari, semua yang cocok tampil, jadi tombol buka tutup dan tampilkan lebih banyak disembunyikan.
// Daftarnya ditempel di luar sidebar supaya tidak terpotong, dengan lebar yang sama dengan tombolnya.
// =========================
import { useCallback, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { readLocal, writeLocal } from '../../shared/storage.js'
import useOutside from '../../shared/useOutside.js'
import { colorStyle } from './color.js'
import { groupProjects, sNONE } from './groups.js'

const sCLOSED = 'DFM_PICK_CLOSED'
const nFIRST = 2 // project per kategori sebelum dibuka, supaya semua kategori cepat terlihat
const nSTEP = 10
const nMAX = 100 // hasil pencarian terbanyak yang tampil

export default function ProjectPicker({ vProject, aProjects, onPick }) {
  const { t } = usePrefs()
  const vButton = useRef(null)
  const vList = useRef(null)
  const vBoth = useMemo(() => ({ current: { contains: (e) => vButton.current?.contains(e) || vList.current?.contains(e) } }), [])
  const [vPlace, setPlace] = useState(null) // null = tertutup
  const [sQuery, setQuery] = useState('')
  const [iActive, setActive] = useState(0)
  const [vMore, setMore] = useState({}) // kategori -> tambahan baris yang dibuka
  const [aClosed, setClosed] = useState(() => (readLocal(sCLOSED) ?? '').split(',').filter(Boolean)) // kategori yang ditutup, diingat di browser ini
  const bSearch = Boolean(sQuery.trim())
  const aGroups = useMemo(() => {
    const now = (v) => Number(v.ProjectId === vProject.ProjectId)
    const aAll = groupProjects(aProjects, sQuery, 'NAME').map((g) => ({ ...g, aRows: [...g.aRows].sort((a, b) => now(b) - now(a)) }))
    return aAll.sort((a, b) => now(b.aRows[0]) - now(a.aRows[0]))
  }, [aProjects, sQuery, vProject.ProjectId])
  const isOpen = (g) => bSearch || !aClosed.includes(g.Id)
  const shown = (g) => (bSearch ? g.aRows : !isOpen(g) ? [] : g.aRows.slice(0, nFIRST + (vMore[g.Id] ?? 0)))
  const aFlat = aGroups.flatMap(shown).slice(0, bSearch ? nMAX : undefined)
  const close = useCallback(() => setPlace(null), [])
  useOutside(vBoth, Boolean(vPlace), close)

  function toggle() {
    if (vPlace) return close()
    const v = vButton.current.getBoundingClientRect()
    setPlace({ top: v.bottom + 4, left: v.left, width: v.width, maxHeight: innerHeight - v.bottom - 16 })
    setQuery('')
    setMore({})
    setActive(0)
  }
  function flip(sId) {
    const a = aClosed.includes(sId) ? aClosed.filter((s) => s !== sId) : [...aClosed, sId]
    setClosed(a)
    writeLocal(sCLOSED, a.join(','))
    setActive(0)
  }
  function pick(v) {
    close()
    onPick(v)
  }
  function key(e) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      const iNew = Math.max(0, Math.min(aFlat.length - 1, iActive + (e.key === 'ArrowDown' ? 1 : -1)))
      setActive(iNew)
      vList.current.querySelectorAll('[role=option]')[iNew]?.scrollIntoView({ block: 'nearest' })
    } else if (e.key === 'Enter' && aFlat[iActive]) {
      e.preventDefault()
      pick(aFlat[iActive])
    }
  }

  return (
    <>
      <button ref={vButton} type="button" className="field-input picker" aria-haspopup="listbox" aria-expanded={Boolean(vPlace)} aria-label={`${t('changeProject')}: ${vProject.Name}`} onClick={toggle}>
        <span className="min-w-0 flex-1 truncate">{vProject.Name}</span>
        <Icon sName="down" />
      </button>
      {vPlace &&
        createPortal(
          <div ref={vList} className="picker-list" style={vPlace}>
            <input type="search" className="field-input" autoFocus placeholder="Search" aria-label={t('catFind')} value={sQuery} onKeyDown={key} onChange={(e) => {
                setQuery(e.target.value)
                setActive(0)
              }} />
            <div role="listbox" aria-label={t('changeProject')} className="picker-rows">
              {aGroups.map((g) => {
                const aRows = g.aRows.filter((v) => aFlat.includes(v))
                const sName = g.Id === sNONE ? t('catNone') : g.Name
                const nLeft = bSearch || !isOpen(g) ? 0 : g.aRows.length - aRows.length
                const nMore = bSearch || !isOpen(g) ? 0 : (vMore[g.Id] ?? 0)
                return (
                  (aRows.length > 0 || !isOpen(g)) && (
                    <div key={g.Id} role="group" aria-label={sName}>
                      {bSearch ? (
                        <p className="picker-group">{sName}</p>
                      ) : (
                        <button type="button" className="picker-group" aria-expanded={isOpen(g)} onClick={() => flip(g.Id)}>
                          <Icon sName="down" />
                          <span className="min-w-0 flex-1 truncate">{sName}</span>
                          {g.aRows.length}
                        </button>
                      )}
                      {aRows.map((v) => (
                        <button key={v.ProjectId} type="button" role="option" aria-selected={aFlat[iActive] === v} aria-current={v.ProjectId === vProject.ProjectId || undefined} onClick={() => pick(v)}>
                          <span className="project-code" style={colorStyle(v.Color)}>{v.Code}</span>
                          <span className="min-w-0 flex-1">
                            <span className="line-clamp-2 leading-snug font-semibold break-words" title={v.Name}>{v.Name}</span>
                            {v.CategoryId && <span className="block text-[13px] text-muted">{v.CategoryId}</span>}
                          </span>
                          {v.ProjectId === vProject.ProjectId && <Icon sName="check" />}
                        </button>
                      ))}
                      {(nLeft > 0 || nMore > 0) && (
                        <p className="picker-more">
                          {nLeft > 0 && (
                            <button type="button" className="link" onClick={() => setMore({ ...vMore, [g.Id]: nMore + nSTEP })}>
                              {t('showMore', { n: Math.min(nLeft, nSTEP) })}
                            </button>
                          )}
                          {nMore > 0 && (
                            <button type="button" className="link" onClick={() => setMore({ ...vMore, [g.Id]: 0 })}>
                              {t('showLess')}
                            </button>
                          )}
                        </p>
                      )}
                    </div>
                  )
                )
              })}
              {!aGroups.length && <p className="p-3 text-muted">{t('catNoMatch')}</p>}
              {bSearch && aFlat.length === nMAX && <p className="p-3 text-[13px] text-muted">{t('catTypeMore')}</p>}
            </div>
          </div>,
          document.body,
        )}
    </>
  )
}
