// =========================
// PROJECT BARU (Admin). Kode diusulkan dari nama sampai diubah sendiri.
// Dengan Timeline: setelah project dibuat, pengisian rencananya langsung terbuka dan boleh dilewati.
// =========================
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiPost } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { nKEEP_DEFAULT } from './keep.js'
import KeepSelect from './KeepSelect.jsx'
import { cleanCode, suggestCode } from './projectCode.js'
import useCategories from './useCategories.js'

export default function NewProjectDialog({ sCategory = '', onClose }) {
  const { t } = usePrefs()
  const { aProjects, put } = useProjects()
  const toast = useToast()
  const navigate = useNavigate()
  const { bBusy, sError, run } = useAction()
  const { aCats, sError: sLoad } = useCategories()
  const [sCat, setCat] = useState(sCategory)
  const vCat = aCats?.find((v) => v.Id === sCat)
  const [sName, setName] = useState('')
  const [sTyped, setTyped] = useState(null)
  const [aLogs, setLogs] = useState(['SIT'])
  const [bPlan, setPlan] = useState(false)
  const [nKeep, setKeep] = useState(nKEEP_DEFAULT)
  const sIdea = suggestCode(sName, aProjects.map((v) => v.Code))
  const sCode = sTyped ?? sIdea
  const vOwner = aProjects.find((v) => v.Code === sCode) // project yang sudah memakai kode ini

  const submit = () =>
    run(async () => {
      const vProject = await apiPost('/projects', { name: sName, code: sCode, keepMonths: nKeep, logs: aLogs, category: sCat })
      put(vProject)
      toast(t('catCreated', { id: vProject.CategoryId }))
      onClose()
      navigate(`/p/${vProject.Code}${bPlan ? '/timeline?new=1' : ''}`)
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
          <Button type="submit" bBusy={bBusy} disabled={!vCat || !sName.trim() || sCode.length < 2 || Boolean(vOwner)}>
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
      <Select sLabel={t('category')} sHint={vCat ? t('catNext', { id: vCat.Next }) : t('catPickHint')} value={vCat ? sCat : ''} onChange={(e) => setCat(e.target.value)}>
        <option value="" disabled>
          {t(aCats || sLoad ? 'catPick' : 'loading')}
        </option>
        {aCats?.map((v) => (
          <option key={v.Id} value={v.Id}>
            {v.Name} ({v.Code})
          </option>
        ))}
      </Select>
      <Notice>{sLoad}</Notice>
      <div className="field">
        <span className="plan-label">{t('firstLogs')}</span>
        <div className="flex flex-wrap gap-x-4 gap-y-1">
          {[['SIT', 'SIT'], ['UAT_INT', 'UAT Internal'], ['UAT_EXT', 'UAT External']].map(([s, sText]) => (
            <label key={s} className="check">
              <input type="checkbox" checked={aLogs.includes(s)} onChange={() => setLogs(aLogs.includes(s) ? aLogs.filter((x) => x !== s) : [...aLogs, s])} />
              {sText}
            </label>
          ))}
        </div>
        <p className="field-hint">{t('firstLogsHint')}</p>
      </div>
      <fieldset className="field">
        <legend className="plan-label">{t('planToo')}</legend>
        {[false, true].map((b) => (
          <label key={String(b)} className="check">
            <input type="radio" name="plan" checked={bPlan === b} onChange={() => setPlan(b)} />
            <span>
              {t(b ? 'withPlan' : 'testOnly')}
              <span className="block text-[13px] font-normal text-muted">{t(b ? 'withPlanHint' : 'testOnlyHint')}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <KeepSelect nValue={nKeep} onChange={setKeep} />
      <Notice>{sError}</Notice>
    </Modal>
  )
}
