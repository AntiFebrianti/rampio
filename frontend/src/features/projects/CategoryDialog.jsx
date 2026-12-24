// =========================
// MENGATUR KATEGORI PROJECT (Admin): nama, kode, tambah, hapus. Disimpan sekaligus.
// Mengganti kode kategori mengganti Project Category ID semua project di dalamnya, jadi disebutkan sebelum disimpan.
// =========================
import { useState } from 'react'
import { apiPut } from '../../shared/api.service.js'
import Icon from '../../shared/Icon.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, IconButton, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { cleanCode } from './projectCode.js'
import useCategories from './useCategories.js'

export default function CategoryDialog({ onClose }) {
  const { t } = usePrefs()
  const { load } = useProjects()
  const toast = useToast()
  const { aCats, sError: sLoad } = useCategories()
  const { bBusy, sError, run } = useAction()
  const [aEdit, setEdit] = useState(null) // null = belum diubah
  const [nNew, setCount] = useState(0) // kunci baris baru
  const aRows = aEdit ?? aCats ?? []
  const set = (iRow, vNew) => setEdit(aRows.map((v, i) => (i === iRow ? { ...v, ...vNew } : v)))
  const aChanged = aRows.filter((v) => v.Used && v.Code !== aCats.find((x) => x.Id === v.Id).Code)

  const save = () =>
    run(async () => {
      await apiPut('/projects/categories', { items: aRows.map((v) => ({ id: v.Id ?? '', name: v.Name, code: v.Code })) })
      await load()
      toast(t('savedWhat', { what: t('categories') }))
      onClose()
    })

  return (
    <Modal
      sTitle={t('categories')}
      onClose={onClose}
      onSubmit={save}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!aEdit || aRows.some((v) => !v.Name.trim() || v.Code.length < 2)}>
            {t('save')}
          </Button>
        </>
      }
    >
      <p className="text-muted">{t('catHint')}</p>
      {aChanged.length > 0 && <Notice sType="warn">{t('catCodeWarn', { list: aChanged.map((v) => `${v.Name} (${v.Used})`).join(', ') })}</Notice>}
      <Notice>{sLoad}</Notice>
      {!aCats && !sLoad && <p className="text-muted">{t('loading')}</p>}
      {aCats && (
        <div className="cat-rows">
          <b>{t('catName')}</b>
          <b>{t('catCode')}</b>
          <span />
          {aRows.map((v, i) => (
            <div key={v.Id ?? v.sKey} className="contents">
              <input className="field-input" aria-label={t('catName')} maxLength={30} value={v.Name} autoFocus={Boolean(v.sKey) && !v.Name} onChange={(e) => set(i, { Name: e.target.value })} />
              <input className="field-input" aria-label={t('catCode')} maxLength={5} autoCapitalize="characters" spellCheck={false} value={v.Code} onChange={(e) => set(i, { Code: cleanCode(e.target.value) })} />
              <IconButton sIcon="trash" sLabel={v.Used ? t('catUsed', { n: v.Used }) : t('catDelete', { name: v.Name })} disabled={Boolean(v.Used)} onClick={() => setEdit(aRows.filter((x) => x !== v))} />
            </div>
          ))}
        </div>
      )}
      {aCats && (
        <Button sKind="plain" className="justify-self-start" onClick={() => {
            setEdit([...aRows, { sKey: `new${nNew}`, Name: '', Code: '', Used: 0 }])
            setCount(nNew + 1)
          }}>
          <Icon sName="plus" />
          {t('catAdd')}
        </Button>
      )}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
