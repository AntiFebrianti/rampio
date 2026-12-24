// =========================
// PINDAH PROJECT di sidebar: daftar yang bisa dicari dengan nama, kode project, atau ID kategori. Terpisah per kategori seperti halaman Projects.
// Tiap kategori menampilkan dua dulu, project yang sedang dibuka selalu termasuk. Saat mencari, semua yang cocok tampil.
// Daftarnya ditempel di luar sidebar, supaya boleh lebih lebar dan tidak terpotong.
// =========================
import { useCallback, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import useOutside from '../../shared/useOutside.js'
import { colorStyle } from './color.js'
import { groupProjects, sNONE } from './groups.js'

const nWIDTH = 320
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
  const bSearch = Boolean(sQuery.trim())
  const aGroups = useMemo(() => {
    const now = (v) => Number(v.ProjectId === vProject.ProjectId)
    return groupProjects(aProjects, sQuery, 'NAME').map((g) => ({ ...g, aRows: [...g.aRows].sort((a, b) => now(b) - now(a)) }))
  }, [aProjects, sQuery, vProject.ProjectId])
  const shown = (g) => (bSearch ? g.aRows : g.aRows.slice(0, nFIRST + (vMore[g.Id] ?? 0)))
  const aFlat = aGroups.flatMap(shown).slice(0, bSearch ? nMAX : undefined)
  const close = useCallback(() => setPlace(null), [])
  useOutside(vBoth, Boolean(vPlace), close)

  function toggle() {
    if (vPlace) return close()
    const v = vButton.current.getBoundingClientRect()
    const nWidth = Math.min(nWIDTH, innerWidth - 16)
    setPlace({ top: v.bottom + 4, left: Math.min(v.left, innerWidth - nWidth - 8), width: nWidth, maxHeight: innerHeight - v.bottom - 16 })
    setQuery('')
    setMore({})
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
            <input type="search" className="field-input" autoFocus placeholder={t('catFind')} aria-label={t('catFind')} value={sQuery} onKeyDown={key} onChange={(e) => {
                setQuery(e.target.value)
                setActive(0)
              }} />
            <div role="listbox" aria-label={t('changeProject')} className="picker-rows">
              {aGroups.map((g) => {
                const aRows = g.aRows.filter((v) => aFlat.includes(v))
                const nLeft = bSearch ? 0 : g.aRows.length - aRows.length
                const nMore = bSearch ? 0 : (vMore[g.Id] ?? 0)
                return (
                  aRows.length > 0 && (
                    <div key={g.Id} role="group" aria-label={g.Id === sNONE ? t('catNone') : g.Name}>
                      <p className="picker-group">{g.Id === sNONE ? t('catNone') : g.Name}</p>
                      {aRows.map((v) => (
                        <button key={v.ProjectId} type="button" role="option" aria-selected={aFlat[iActive] === v} aria-current={v.ProjectId === vProject.ProjectId || undefined} onClick={() => pick(v)}>
                          <span className="project-code" style={colorStyle(v.Color)}>{v.Code}</span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate font-semibold">{v.Name}</span>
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
              {!aFlat.length && <p className="p-3 text-muted">{t('catNoMatch')}</p>}
              {bSearch && aFlat.length === nMAX && <p className="p-3 text-[13px] text-muted">{t('catTypeMore')}</p>}
            </div>
          </div>,
          document.body,
        )}
    </>
  )
}
