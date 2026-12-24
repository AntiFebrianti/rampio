// =========================
// ATUR AKSES: semua project milik satu user, atau semua user di satu project. Daftarnya ke bawah dan bisa dicari,
// jadi tidak perlu digeser ke samping walaupun project-nya banyak.
// Perubahan baru berlaku setelah Simpan, supaya salah klik tidak langsung membuka data client ke orang lain.
// =========================
import { useState } from 'react'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { aACCESS, matches } from './access.js'
import { colorStyle } from '../projects/color.js'

// aItems = [{ iId, sName, sSub, sCode, sColor, sAccess }]; onSave({ id: akses }) menyimpan hanya yang berubah
export default function AccessDialog({ sTitle, sHint, sSubmit, sSearch, aItems, onSave, onClose }) {
  const { t } = usePrefs()
  const { bBusy, sError, run } = useAction()
  const [vChanges, setChanges] = useState({})
  const [sFind, setFind] = useState('')
  const [bOnly, setOnly] = useState(false) // hanya yang punya akses atau baru diubah
  // Urutan ditetapkan saat dibuka (yang punya akses di atas), supaya baris tidak berpindah ketika diubah
  const [aOrder] = useState(() => [...aItems].sort((x, y) => (x.sAccess === 'NONE') - (y.sAccess === 'NONE')).map((v) => v.iId))
  const aAll = aOrder.map((i) => aItems.find((v) => v.iId === i)).filter(Boolean)
  const nChanged = Object.keys(vChanges).length
  const nHave = aAll.filter((v) => (vChanges[v.iId] ?? v.sAccess) !== 'NONE').length
  const aShown = aAll.filter((v) => matches(sFind, v.sName, v.sSub ?? '', v.sCode ?? '') && (!bOnly || v.sAccess !== 'NONE' || v.iId in vChanges))

  function change(pItem, pAccess) {
    const { [pItem.iId]: _, ...vRest } = vChanges
    setChanges(pAccess === pItem.sAccess ? vRest : { ...vRest, [pItem.iId]: pAccess })
  }

  return (
    <Modal
      bWide
      sTitle={sTitle}
      onClose={onClose}
      onSubmit={() => nChanged && run(async () => { await onSave(vChanges); onClose() })}
      vFoot={
        <>
          <span className="mr-auto self-center text-muted">{nChanged > 0 && t('changedCount', { n: nChanged })}</span>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!nChanged}>
            {sSubmit ?? t('save')}
          </Button>
        </>
      }
    >
      <p className="text-muted">{sHint}</p>
      <div className="flex flex-wrap items-center gap-2.5">
        <input type="search" className="field-input flex-1 basis-52" placeholder={sSearch} aria-label={sSearch} value={sFind} onChange={(e) => setFind(e.target.value)} />
        <div className="segmented">
          <button type="button" aria-pressed={!bOnly} onClick={() => setOnly(false)}>
            {t('accessAll', { n: aAll.length })}
          </button>
          <button type="button" aria-pressed={bOnly} onClick={() => setOnly(true)}>
            {t('accessHave', { n: nHave })}
          </button>
        </div>
      </div>
      <Notice>{sError}</Notice>
      <ul className="access-list">
        {aShown.map((v) => {
          const sNow = vChanges[v.iId] ?? v.sAccess
          return (
            <li key={v.iId} className={v.iId in vChanges ? 'is-changed' : ''}>
              {v.sCode && <span className="project-code" style={colorStyle(v.sColor)}>{v.sCode}</span>}
              <span className="min-w-0 flex-1 basis-40">
                <b className="block truncate">{v.sName}</b>
                {v.sSub && <span className="block truncate text-[13px] text-muted">{v.sSub}</span>}
              </span>
              <span className="access-pick" role="radiogroup" aria-label={v.sName}>
                {aACCESS.map(([sValue, sText]) => (
                  <button key={sValue} type="button" role="radio" aria-checked={sNow === sValue} className={`is-${sValue.toLowerCase()}`} disabled={bBusy} onClick={() => change(v, sValue)}>
                    {sText}
                  </button>
                ))}
              </span>
            </li>
          )
        })}
        {!aShown.length && <li className="text-muted">{t('noMatch')}</li>}
      </ul>
    </Modal>
  )
}
