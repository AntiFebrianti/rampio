// HAPUS PROJECT (Admin): kode project diketik ulang. Isinya disimpan dan bisa dipulihkan dari halaman Projects.
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiFetch, apiPost } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function DeleteProject({ vProject }) {
  const { t } = usePrefs()
  const { load } = useProjects()
  const toast = useToast()
  const navigate = useNavigate()
  const { bBusy, sError, setError, run } = useAction()
  const [sCode, setCode] = useState(null) // null = dialog tertutup
  const [vBackup, setBackup] = useState(null)
  const bOpen = sCode !== null

  useEffect(() => {
    if (bOpen) apiFetch('/projects/backup/status').then(setBackup, () => {})
  }, [bOpen])

  function close() {
    setCode(null)
    setError('')
  }
  const submit = () =>
    run(async () => {
      await apiPost(`/projects/${vProject.ProjectId}/delete`, { code: sCode })
      toast(t('projectDeleted', { name: vProject.Name }))
      navigate('/')
      await load()
    })

  return (
    <section className="card project-panel">
      <div>
        <h2 className="text-lg font-bold">{t('deleteProject')}</h2>
        <p className="text-muted">{t('deleteProjectHint')}</p>
      </div>
      <Button sKind="danger" className="justify-self-start" onClick={() => setCode('')}>
        {t('deleteProject')}
      </Button>
      {bOpen && (
        <Modal
          sTitle={t('deleteTitle', { id: vProject.Name })}
          onClose={close}
          onSubmit={submit}
          vFoot={
            <>
              <Button sKind="plain" onClick={close}>
                {t('cancel')}
              </Button>
              <Button type="submit" sKind="danger" bBusy={bBusy} disabled={sCode.trim().toUpperCase() !== vProject.Code}>
                {t('deleteProject')}
              </Button>
            </>
          }
        >
          <p>{t('deleteWhat')}</p>
          <p className="text-muted">{vBackup?.LastAt ? t('lastBackup', { date: formatDateTime(vBackup.LastAt) }) : vBackup && t('noBackup')}</p>
          <Field sLabel={t('typeCode', { code: vProject.Code })} autoComplete="off" maxLength={20} value={sCode} onChange={(e) => setCode(e.target.value)} />
          <Notice>{sError}</Notice>
        </Modal>
      )}
    </section>
  )
}
