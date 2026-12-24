// =========================
// TRASH PROJECT (Admin): pulihkan, atau hapus permanen. Setelah 30 hari terhapus sendiri (backend/services/project/trash.py).
// =========================
import { useCallback, useEffect, useState } from 'react'
import { apiFetch, apiPost } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import Icon from '../../shared/Icon.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function Trash() {
  const { t } = usePrefs()
  const { load: loadProjects } = useProjects()
  const toast = useToast()
  const { bBusy, sError, setError, run } = useAction()
  const [aGone, setGone] = useState([])
  const [bOpen, setOpen] = useState(false)
  const [vPurge, setPurge] = useState(null) // project yang akan dihapus permanen
  const [sCode, setCode] = useState('')
  const [nLeft, setLeft] = useState(0) // sisa gambar selama dihapus

  const load = useCallback(() => apiFetch('/projects/trash/list').then(setGone, () => {}), [])
  useEffect(() => {
    load()
  }, [load])

  function back() {
    if (bBusy) return // penghapusan yang berjalan ditunggu sampai selesai
    setPurge(null)
    setCode('')
    setError('')
  }
  function close() {
    if (bBusy) return
    back()
    setOpen(false)
  }
  const restore = (v) =>
    run(async () => {
      await apiPost(`/projects/trash/${v.ProjectId}/restore`)
      toast(t('projectRestored', { name: v.Name }))
      await Promise.all([load(), loadProjects()])
    })
  const purge = () =>
    run(
      async () => {
        for (let v = {}; !v.Done; ) {
          v = await apiPost(`/projects/trash/${vPurge.ProjectId}/purge`, { code: sCode })
          setLeft(v.Left)
        }
        toast(t('trashDone', { name: vPurge.Name }))
        setPurge(null)
        setCode('')
        await load()
      },
      () => {
        load() // yang terhenti di tengah tampil sebagai "belum selesai"
      },
    )

  return (
    <>
      <Button sKind="plain" onClick={() => setOpen(true)}>
        <Icon sName="trash" />
        Trash{aGone.length > 0 && ` (${aGone.length})`}
      </Button>
      {bOpen && !vPurge && (
        <Modal
          sTitle="Trash"
          onClose={close}
          vFoot={
            <Button sKind="plain" onClick={close}>
              {t('close')}
            </Button>
          }
        >
          <p className="text-muted">{t('trashHint')}</p>
          {!aGone.length && <p>{t('trashEmpty')}</p>}
          <ul className="trash-list">
            {aGone.map((v) => (
              <li key={v.ProjectId}>
                <span className="min-w-0 flex-1 basis-52">
                  <b>{v.Code}</b> {v.Name}
                  <small>{t('trashedBy', { name: v.DeletedBy, date: formatDateTime(v.DeletedAt) })}</small>
                  <small className={v.Purging || v.DaysLeft <= 7 ? 'text-danger' : ''}>{v.Purging ? t('trashHalf') : t('trashDays', { n: v.DaysLeft })}</small>
                </span>
                {!v.Purging && (
                  <Button bSmall sKind="plain" disabled={bBusy} onClick={() => restore(v)}>
                    {t('restore')}
                  </Button>
                )}
                <Button bSmall sKind="danger" disabled={bBusy} onClick={() => setPurge(v)}>
                  {t('trashPurge')}
                </Button>
              </li>
            ))}
          </ul>
          <Notice>{sError}</Notice>
        </Modal>
      )}
      {bOpen && vPurge && (
        <Modal
          key="purge"
          sTitle={t('trashTitle', { name: vPurge.Name })}
          onClose={back}
          onSubmit={purge}
          vFoot={
            <>
              <Button sKind="plain" disabled={bBusy} onClick={back}>
                {t('cancel')}
              </Button>
              <Button type="submit" sKind="danger" bBusy={bBusy} disabled={sCode.trim().toUpperCase() !== vPurge.Code}>
                {t('trashPurge')}
              </Button>
            </>
          }
        >
          <p>{t('trashWhat')}</p>
          <p className="text-muted">{t('trashBackup')}</p>
          <Field sLabel={t('typeCode', { code: vPurge.Code })} autoComplete="off" maxLength={20} disabled={bBusy} value={sCode} onChange={(e) => setCode(e.target.value)} />
          {bBusy && <Notice sType="info">{t('trashBusy', { n: nLeft })}</Notice>}
          <Notice>{sError}</Notice>
        </Modal>
      )}
    </>
  )
}
