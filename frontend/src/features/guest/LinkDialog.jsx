// Membuat atau mengubah satu link client. Ganti alamat dan Matikan harus diklik dua kali.
import { useState } from 'react'
import { apiDelete, apiPost, apiPut } from '../../shared/api.service.js'
import { formatDate } from '../../shared/format.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { nMAX_PEOPLE, readPeople } from './people.js'
import PeopleInput from './PeopleInput.jsx'

const aINTERNAL = ['UT', 'SIT'] // biasanya hanya untuk tim, jadi tidak dicentang di awal

export default function LinkDialog({ sPath, vLink, aLogs, aOthers, onSaved, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [sLabel, setLabel] = useState(vLink?.Label ?? '')
  const [sAccess, setAccess] = useState(vLink?.Access ?? 'EDIT')
  const [aPick, setPick] = useState(() => vLink?.Logs ?? aLogs.filter((v) => !aINTERNAL.includes(v.Type)).map((v) => v.Code))
  const [sDays, setDays] = useState(vLink ? '' : '30')
  const [sMode, setMode] = useState(vLink?.Mode ?? 'PEOPLE')
  const [aKept, setKept] = useState(vLink?.People ?? [])
  const [sText, setText] = useState('')
  const [aOut, setOut] = useState([]) // email dari teks tempelan yang dibuang lagi
  const [sAsk, setAsk] = useState('') // RENEW | CLOSE, menunggu klik kedua

  // Dua link untuk log yang sama saling melihat isinya, termasuk nama orangnya
  const aShared = aOthers.filter((v) => v.Logs.some((s) => aPick.includes(s))).map((v) => v.Label)

  const vRead = readPeople(sText)
  const aPeople = [...aKept, ...vRead.aGood.filter((v) => !aOut.includes(v.Email) && !aKept.some((x) => x.Email === v.Email))]
  const bPeople = sMode === 'PEOPLE'
  const bNoOne = bPeople && !aPeople.length
  const remove = (pEmail) => {
    setKept((a) => a.filter((v) => v.Email !== pEmail))
    setOut((a) => [...a, pEmail])
  }

  const save = () =>
    run(async () => {
      const vBody = { label: sLabel, access: sAccess, logs: aPick, days: sDays ? Number(sDays) : null, mode: sMode, people: bPeople ? aPeople.map((v) => ({ email: v.Email, name: v.Name })) : [] }
      onSaved(await (vLink ? apiPut(`${sPath}/${vLink.LinkId}`, vBody) : apiPost(sPath, vBody)), !vLink)
      if (vLink) toast(t('savedWhat', { what: `Link ${sLabel}` }))
    })
  const danger = (pAction) =>
    sAsk !== pAction
      ? setAsk(pAction)
      : run(async () => {
          onSaved(await (pAction === 'CLOSE' ? apiDelete(`${sPath}/${vLink.LinkId}`) : apiPost(`${sPath}/${vLink.LinkId}/renew`)))
          toast(t(pAction === 'CLOSE' ? 'linkClosed' : 'linkRenewed'))
        })

  return (
    <Modal
      sTitle={t(vLink ? 'linkEditTitle' : 'linkNew')}
      onClose={onClose}
      onSubmit={save}
      aNeed={[[sLabel.trim().length < 2, t('linkLabel')], [!aPick.length, t('linkLogs')], [bNoOne, t('linkPaste')]]}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={sLabel.trim().length < 2 || !aPick.length || bNoOne || (bPeople && aPeople.length > nMAX_PEOPLE)}>
            {t(vLink ? 'save' : 'linkCreate')}
          </Button>
        </>
      }
    >
      <Field sLabel={t('linkLabel')} sHint={t('linkLabelHint', { label: sLabel.trim() || 'Tim Finance' })} maxLength={35} placeholder="Tim Finance" value={sLabel} onChange={(e) => setLabel(e.target.value)} />
      <PeopleInput
        {...{ sMode, setMode, sText, aPeople, vRead }}
        setText={(s) => {
          setText(s)
          setOut([])
        }}
        onRemove={remove}
      />
      <Select sLabel={t('linkAccess')} sHint={t(sAccess === 'EDIT' ? 'linkEditRule' : 'linkViewRule')} value={sAccess} onChange={(e) => setAccess(e.target.value)}>
        <option value="EDIT">Edit</option>
        <option value="VIEW">View</option>
      </Select>
      <fieldset className="grid gap-2">
        <legend className="mb-1.5 font-semibold">{t('linkLogs')}</legend>
        {aLogs.map((v) => (
          <label key={v.Code} className="flex items-center gap-2.5">
            <input type="checkbox" checked={aPick.includes(v.Code)} onChange={(e) => setPick((a) => (e.target.checked ? [...a, v.Code] : a.filter((s) => s !== v.Code)))} />
            {v.Name}
            {aINTERNAL.includes(v.Type) && <span className="text-muted">({t('linkInternal')})</span>}
          </label>
        ))}
        {aShared.length > 0 && <Notice sType="warn">{t('linkShared', { names: aShared.join(', ') })}</Notice>}
      </fieldset>
      <Select sLabel={t('linkDays')} value={sDays} onChange={(e) => setDays(e.target.value)}>
        {vLink && <option value="">{t('linkKeep', { date: formatDate(vLink.ExpiresAt) })}</option>}
        {[7, 30, 90].map((n) => (
          <option key={n} value={n}>
            {t('linkDaysFrom', { n })}
          </option>
        ))}
      </Select>
      {sAccess === 'EDIT' && <Notice sType="info">{t(bPeople ? 'linkRiskPEOPLE' : 'linkRisk')}</Notice>}
      {vLink && (
        <div className="grid gap-2 border-t border-line pt-4">
          <p className="text-muted">{t('linkLeak')}</p>
          <div className="flex flex-wrap gap-2">
            <Button sKind="danger" bSmall disabled={bBusy} onClick={() => danger('RENEW')}>
              {t(sAsk === 'RENEW' ? 'linkSure' : 'linkRenew')}
            </Button>
            <Button sKind="danger" bSmall disabled={bBusy} onClick={() => danger('CLOSE')}>
              {t(sAsk === 'CLOSE' ? 'linkSure' : 'linkClose')}
            </Button>
          </div>
        </div>
      )}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
