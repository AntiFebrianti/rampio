// Menambah aturan notifikasi: log jenis apa, kejadian apa, dan role yang menerima
import { useState } from 'react'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { aROLES, eventName, logName } from './rules.js'

export default function RuleDialog({ vChoices, onSave, onClose }) {
  const { t } = usePrefs()
  const { bBusy, sError, run } = useAction()
  const [sType, setType] = useState('SIT')
  const [iEvent, setEvent] = useState(0)
  const [aRoles, setRoles] = useState(['VIEW', 'EDIT', 'MANAGE'])
  const vEvent = vChoices[sType][iEvent]

  const save = () =>
    run(async () => {
      await onSave({ logType: sType, field: vEvent.Field, value: vEvent.Value, roles: aRoles })
      onClose()
    })

  return (
    <Modal
      sTitle={t('nsAdd')}
      onClose={onClose}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button bBusy={bBusy} disabled={!aRoles.length} onClick={save}>
            {t('nsAdd')}
          </Button>
        </>
      }
    >
      <Select sLabel={t('nsLog')} value={sType} onChange={(e) => {
          setType(e.target.value)
          setEvent(0)
        }}>
        {Object.keys(vChoices).map((s) => (
          <option key={s} value={s}>
            {logName(s)}
          </option>
        ))}
      </Select>
      <Select sLabel={t('nsWhen')} value={iEvent} onChange={(e) => setEvent(Number(e.target.value))}>
        {vChoices[sType].map((v, i) => (
          <option key={`${v.Field}${v.Value}`} value={i}>
            {eventName(t, v)}
          </option>
        ))}
      </Select>
      <fieldset className="field">
        <legend className="mb-1 font-semibold">{t('nsWho')}</legend>
        <div className="grid grid-cols-2">
          {aROLES.map((s) => (
            <label key={s} className="check">
              <input type="checkbox" checked={aRoles.includes(s)} onChange={() => setRoles(aRoles.includes(s) ? aRoles.filter((x) => x !== s) : [...aRoles, s])} />
              {t(`nsRole${s}`)}
            </label>
          ))}
        </div>
      </fieldset>
      {vEvent.Field === 'ADDED' && ['UT', 'SIT', 'UAT_INT'].includes(sType) && <Notice sType="warn">{t('nsNoisy')}</Notice>}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
