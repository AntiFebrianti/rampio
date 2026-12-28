// =========================
// PROJECT BARU. Admin: langsung dibuat. Manage: diajukan dulu dan menunggu persetujuan Admin. vRequest = pengajuan yang diperbaiki.
// Kode diusulkan dari nama sampai diubah sendiri.
// Dengan Timeline: setelah project dibuat, pengisian rencananya langsung terbuka dan boleh dilewati.
// =========================
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiPost, apiPut } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { nKEEP_DEFAULT } from './keep.js'
import KeepSelect from './KeepSelect.jsx'
import PeopleAccess, { accessMap } from './PeopleAccess.jsx'
import { cleanCode, suggestCode } from './projectCode.js'
import useCategories from './useCategories.js'

export default function NewProjectDialog({ sCategory = '', vRequest, onRequests, onClose }) {
  const { t } = usePrefs()
  const { bAdmin, vUser } = useAuth()
  const { aProjects, put } = useProjects()
  const toast = useToast()
  const navigate = useNavigate()
  const { bBusy, sError, run } = useAction()
  const { aCats, sError: sLoad } = useCategories()
  const [sCat, setCat] = useState(vRequest ? (vRequest.Category?.Id ?? '') : sCategory)
  const vCat = aCats?.find((v) => v.Id === sCat)
  const [sName, setName] = useState(vRequest?.Name ?? '')
  const [sTyped, setTyped] = useState(vRequest?.Code ?? null)
  const [aLogs, setLogs] = useState(vRequest?.Logs ?? ['SIT'])
  const [bPlan, setPlan] = useState(vRequest?.Plan ?? false)
  const [aPeople, setPeople] = useState(vRequest?.People ?? [{ UserId: vUser.UserId, Name: vUser.DisplayName, Access: 'MANAGE' }])
  const [nKeep, setKeep] = useState(nKEEP_DEFAULT)
  const sIdea = suggestCode(sName, aProjects.map((v) => v.Code))
  const sCode = sTyped ?? sIdea
  const vOwner = aProjects.find((v) => v.Code === sCode) // project yang sudah memakai kode ini

  const submit = () =>
    run(async () => {
      if (!bAdmin) {
        const vBody = { name: sName, code: sCode, logs: aLogs, category: vCat ? sCat : '', plan: bPlan, access: accessMap(aPeople) }
        onRequests(await (vRequest ? apiPut(`/projects/requests/${vRequest.RequestId}`, vBody) : apiPost('/projects/requests', vBody)))
        toast(t('rqSent'))
        return onClose()
      }
      const vProject = await apiPost('/projects', { name: sName, code: sCode, keepMonths: nKeep, logs: aLogs, category: vCat ? sCat : '' })
      put(vProject)
      toast(vProject.CategoryId ? t('catCreated', { id: vProject.CategoryId }) : t('projectCreated'))
      onClose()
      navigate(`/p/${vProject.Code}${bPlan ? '/timeline?new=1' : ''}`)
    })

  return (
    <Modal
      sTitle={t(bAdmin ? 'newProject' : 'rqNew')}
      onClose={onClose}
      onSubmit={submit}
      aNeed={[[!sName.trim(), t('projectName')], [sCode.length < 2, t('projectCode')]]}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!sName.trim() || sCode.length < 2 || Boolean(vOwner)}>
            {t(bAdmin ? 'create' : 'rqSend')}
          </Button>
        </>
      }
    >
      {!bAdmin && <Notice sType="info">{t('rqHint')}</Notice>}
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
      <Select sLabel={t('category')} sHint={vCat?.Next ? t('catNext', { id: vCat.Next }) : t('catLater')} value={vCat ? sCat : ''} onChange={(e) => setCat(e.target.value)}>
        <option value="">{t(aCats || sLoad ? 'catNone' : 'loading')}</option>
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
              <span className="block text-[13px] font-normal text-muted">{t(!b ? 'testOnlyHint' : bAdmin ? 'withPlanHint' : 'rqPlanHint')}</span>
            </span>
          </label>
        ))}
      </fieldset>
      {bAdmin ? <KeepSelect nValue={nKeep} onChange={setKeep} /> : <PeopleAccess aRows={aPeople} iFixed={vUser.UserId} onChange={setPeople} />}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
