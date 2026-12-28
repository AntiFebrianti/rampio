// =========================
// LOG BARU (Admin & Manage). UAT Internal = skenario dari tim sendiri, UAT External = client memakai skenarionya sendiri.
// =========================
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiFetch, apiPost, apiPut } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import PhaseSelect from '../plan/PhaseSelect.jsx'
import { aLOG_TYPES, cleanCode, isTestType, vUAT_TYPES } from './logTypes.js'

export default function NewLogDialog({ vProject, aLogs, onSaved, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const navigate = useNavigate()
  const { bBusy, sError, run } = useAction()
  const [sType, setType] = useState('UAT')
  const [sUat, setUat] = useState('UAT_INT')
  const [sName, setName] = useState(null) // null = memakai nama usulan
  const [sCode, setCode] = useState(null)
  const [iPhase, setPhase] = useState(0)
  const sReal = sType === 'UAT' ? sUat : sType
  const vIdea = sType === 'UAT' ? vUAT_TYPES[sUat] : aLOG_TYPES.find((v) => v.sType === sType)
  const bTaken = (s) => aLogs.some((v) => v.Code === s)
  const sNameNow = sName ?? (aLogs.some((v) => v.Name === vIdea.sName) ? '' : vIdea.sName)
  const sCodeNow = sCode ?? (sName !== null || !vIdea.sCode || bTaken(vIdea.sCode) ? cleanCode(sNameNow.replace(/^log\s+/i, '')).slice(0, 3) : vIdea.sCode)

  const submit = () =>
    run(async () => {
      const sPath = `/projects/${vProject.ProjectId}`
      onSaved(await apiPost(`${sPath}/logs`, { name: sNameNow, code: sCodeNow, type: sReal }))
      if (iPhase) {
        await apiPut(`${sPath}/plan/logs`, { links: { [sCodeNow]: iPhase } })
        onSaved(await apiFetch(`${sPath}/logs`))
      }
      toast(t('logCreated', { name: sNameNow }))
      onClose()
      navigate(`/p/${vProject.Code}/log/${sCodeNow}`)
    })

  return (
    <Modal
      sTitle={t('newLog')}
      onClose={onClose}
      onSubmit={submit}
      aNeed={[[!sNameNow.trim(), t('logName')], [sCodeNow.length < 2, t('logCode')]]}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!sNameNow.trim() || sCodeNow.length < 2}>
            {t('create')}
          </Button>
        </>
      }
    >
      <Select
        sLabel={t('logType')}
        value={sType}
        onChange={(e) => {
          setType(e.target.value)
          setName(null)
          setCode(null)
        }}
      >
        {aLOG_TYPES.map((v) => (
          <option key={v.sType} value={v.sType}>
            {v.sText}
          </option>
        ))}
      </Select>
      {sType === 'UAT' && (
        <Select sLabel={t('logMaker')} value={sUat} onChange={(e) => setUat(e.target.value)}>
          {Object.entries(vUAT_TYPES).map(([s, v]) => (
            <option key={s} value={s}>
              {v.sText} - {t(`maker${s}`)}
            </option>
          ))}
        </Select>
      )}
      <Field sLabel={t('logName')} maxLength={40} placeholder="Log Training" value={sNameNow} onChange={(e) => setName(e.target.value)} />
      <Field sLabel={t('logCode')} sHint={t('logCodeHint', { id: `${vProject.Code}-${sCodeNow || 'TRN'}-0001` })} maxLength={5} spellCheck={false} value={sCodeNow} onChange={(e) => setCode(cleanCode(e.target.value))} />
      <PhaseSelect iProject={vProject.ProjectId} iPhase={iPhase} onChange={setPhase} />
      <Notice sType="info">{t(sReal === 'UT' ? 'ruleUT' : isTestType(sReal) ? 'ruleTest' : 'ruleIssue')}</Notice>
      <Notice>{sError}</Notice>
    </Modal>
  )
}
