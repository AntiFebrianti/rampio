// =========================
// PROJECT BARU (Admin). Kode diusulkan dari nama sampai diubah sendiri.
// =========================
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiPost } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { nKEEP_DEFAULT } from './keep.js'
import KeepSelect from './KeepSelect.jsx'
import { cleanCode, suggestCode } from './projectCode.js'

export default function NewProjectDialog({ onClose }) {
  const { t } = usePrefs()
  const { aProjects, put } = useProjects()
  const toast = useToast()
  const navigate = useNavigate()
  const { bBusy, sError, run } = useAction()
  const [sName, setName] = useState('')
  const [sTyped, setTyped] = useState(null)
  const [nKeep, setKeep] = useState(nKEEP_DEFAULT)
  const sIdea = suggestCode(sName, aProjects.map((v) => v.Code))
  const sCode = sTyped ?? sIdea
  const vOwner = aProjects.find((v) => v.Code === sCode) // project yang sudah memakai kode ini

  const submit = () =>
    run(async () => {
      const vProject = await apiPost('/projects', { name: sName, code: sCode, keepMonths: nKeep })
      put(vProject)
      toast(t('projectCreated'))
      onClose()
      navigate(`/p/${vProject.Code}`)
    })

  return (
    <Modal
      sTitle={t('newProject')}
      onClose={onClose}
      onSubmit={submit}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!sName.trim() || sCode.length < 2 || Boolean(vOwner)}>
            {t('create')}
          </Button>
        </>
      }
    >
      <Field sLabel={t('projectName')} maxLength={60} value={sName} onChange={(e) => setName(e.target.value)} />
      <Field sLabel={t('projectCode')} sHint={t('codeHint', { code: sCode || 'MYF' })} maxLength={5} autoCapitalize="characters" spellCheck={false} value={sCode} onChange={(e) => setTyped(cleanCode(e.target.value))} />
      {vOwner && (
        <div className="notice notice-error flex flex-wrap items-center gap-x-3 gap-y-2" role="alert">
          {t('codeTaken', { code: sCode, name: vOwner.Name })}
          {sIdea && (
            <Button bSmall sKind="plain" onClick={() => setTyped(sIdea)}>
              {t('useCode', { code: sIdea })}
            </Button>
          )}
        </div>
      )}
      <KeepSelect nValue={nKeep} onChange={setKeep} />
      <Notice>{sError}</Notice>
    </Modal>
  )
}
