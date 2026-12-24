// =========================
// PENGATURAN PROJECT (Admin): nama, kategori & lama riwayat.
// Memendekkan durasi menghapus riwayat lama, jadi jumlahnya ditampilkan dan harus disetujui dulu.
// =========================
import { useEffect, useState } from 'react'
import { apiFetch, apiPut } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import KeepSelect from './KeepSelect.jsx'
import useCategories from './useCategories.js'

const toMb = (n) => (n / 1024 / 1024).toFixed(n && n < 1048576 ? 1 : 0)

export default function ProjectSettings({ vProject }) {
  const { t } = usePrefs()
  const { bAdmin } = useAuth()
  const { put } = useProjects()
  const toast = useToast()
  const { bBusy, sError, setError, run } = useAction()
  const [sName, setName] = useState(vProject.Name)
  const { aCats } = useCategories(true)
  const sOldCat = vProject.Category?.Id ?? ''
  const bMayCat = bAdmin || !sOldCat // Manage hanya mengisi yang masih kosong
  const [sCat, setCat] = useState(sOldCat)
  const [nKeep, setKeep] = useState(vProject.KeepMonths)
  const [nDelete, setDelete] = useState(0) // jumlah riwayat yang akan terhapus, menunggu persetujuan
  const [vUse, setUse] = useState(null) // pemakaian ruang gambar
  const bChanged = sName.trim() !== vProject.Name || nKeep !== vProject.KeepMonths || sCat !== sOldCat

  useEffect(() => {
    if (bAdmin) apiFetch(`/projects/${vProject.ProjectId}/files-usage`).then(setUse, () => {})
  }, [bAdmin, vProject.ProjectId])

  const save = (pConfirm) =>
    run(
      async () => {
        const sPath = `/projects/${vProject.ProjectId}`
        const vNew = bAdmin ? await apiPut(sPath, { name: sName, keepMonths: nKeep, confirm: pConfirm, category: sCat }) : await apiPut(`${sPath}/category`, { category: sCat })
        put(vNew)
        setName(vNew.Name)
        setDelete(0)
        toast(t('savedWhat', { what: t('projectSettings') }))
      },
      (vErr) => {
        const bAsk = vErr.sCode === 'KEEP_SHORTER' // bukan gagal, melainkan perlu konfirmasi
        if (bAsk) setError('')
        setDelete(bAsk ? vErr.aData.Count : 0)
        return bAsk
      },
    )

  function submit(e) {
    e.preventDefault()
    save(false)
  }

  return (
    <form className="card project-panel" onSubmit={submit}>
      <div>
        <h2 className="text-lg font-bold">{t('projectSettings')}</h2>
        {!bAdmin && <p className="text-muted">{t(bMayCat ? 'catFillHint' : 'adminOnly')}</p>}
      </div>
      <Field sLabel={t('projectName')} maxLength={60} value={sName} onChange={(e) => setName(e.target.value)} disabled={!bAdmin} />
      <Select sLabel={t('category')} sHint={sCat !== sOldCat ? t(bAdmin ? 'catMoveHint' : 'catOnce') : vProject.CategoryId ? `Project Category ID: ${vProject.CategoryId}` : t('catPickHint')} value={sCat} disabled={!bMayCat || !aCats} onChange={(e) => setCat(e.target.value)}>
        <option value="">{t('catNone')}</option>
        {(aCats ?? (vProject.Category ? [vProject.Category] : [])).map((v) => (
          <option key={v.Id} value={v.Id}>
            {v.Name} ({v.Code})
          </option>
        ))}
      </Select>
      <KeepSelect nValue={nKeep} onChange={setKeep} disabled={!bAdmin} />
      {vUse && (
        <p className={!vUse.Cloud && vUse.Total > vUse.Max * 0.8 ? 'text-danger' : 'text-muted'}>
          {t(vUse.Cloud ? 'picCloud' : 'picUsage', { a: toMb(vUse.Project), b: toMb(vUse.Total), c: toMb(vUse.Max) })}
        </p>
      )}
      <Notice>{sError}</Notice>
      {bMayCat && (
        <Button type="submit" className="justify-self-start" bBusy={bBusy} disabled={!bChanged || !sName.trim()}>
          {t('save')}
        </Button>
      )}
      {nDelete > 0 && (
        <Modal
          sTitle={t('keepWarnTitle')}
          onClose={() => setDelete(0)}
          vFoot={
            <>
              <Button sKind="plain" onClick={() => setDelete(0)}>
                {t('cancel')}
              </Button>
              <Button sKind="danger" bBusy={bBusy} onClick={() => save(true)}>
                {t('keepConfirm')}
              </Button>
            </>
          }
        >
          <p>{t('keepWarn', { n: nDelete, m: nKeep })}</p>
        </Modal>
      )}
    </form>
  )
}
