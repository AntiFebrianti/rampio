// =========================
// RESTORE (Admin): 1) pilih caranya dan lihat akibatnya  2) kode project dan password. Keadaan sekarang di-backup dulu oleh server.
// =========================
import { useEffect, useState } from 'react'
import { apiFetch, apiPost } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Field, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

export default function RestoreDialog({ vProject, sPath, vItem, onDone, onClose }) {
  const { t } = usePrefs()
  const { bBusy, sError, setError, run, runLoad } = useAction()
  const [vPlan, setPlan] = useState(null)
  const [sMode, setMode] = useState('MISSING')
  const [bConfirm, setConfirm] = useState(false)
  const [sCode, setCode] = useState('')
  const [sPassword, setPassword] = useState('')

  useEffect(() => {
    runLoad(async () => {
      const v = await apiFetch(`${sPath}/preview`)
      setPlan(v)
      if (isEmpty(v, 'MISSING') && !isEmpty(v, 'ALL')) setMode('ALL')
    })
  }, [sPath, runLoad])

  const names = (v) => v.Names.join(', ') + (v.Count > v.Names.length ? ` ${t('bkMore', { n: v.Count - v.Names.length })}` : '')
  const line = (sKey, v) => v.Count > 0 && t(sKey, { n: v.Count, list: names(v) })

  function effects(sWhich) {
    if (isEmpty(vPlan, sWhich)) return [t(sWhich === 'MISSING' ? 'bkNoMissing' : 'bkSame')]
    const v = vPlan[sWhich]
    if (sWhich === 'MISSING') return [line('bkBack', v.Rows), line('bkLogs', v.Logs), line('bkPhases', v.Phases), v.PicturesBack > 0 && t('bkPictures', { n: v.PicturesBack }), v.Master > 0 && t('bkMaster', { n: v.Master }), t('bkOthersStay')]
    return [line('bkBack', v.Rows), line('bkChanged', v.Changed), line('bkGone', v.Gone), v.PicturesBack > 0 && t('bkPictures', { n: v.PicturesBack }), v.Other && t('bkOther')]
  }
  const vPicked = vPlan?.[sMode]
  const bNothing = !vPlan || isEmpty(vPlan, sMode)
  const back = () => {
    if (bBusy) return
    setConfirm(false)
    setPassword('')
    setError('')
  }
  const submit = () =>
    run(
      async () => onDone((await apiPost(`${sPath}/restore`, { mode: sMode, code: sCode, password: sPassword })).Rows),
      () => setPassword(''),
    )

  if (bConfirm)
    return (
      <Modal
        key="confirm"
        sTitle={t(sMode === 'ALL' ? 'bkAskAll' : 'bkAskMissing', { code: vProject.Code })}
        onClose={back}
        onSubmit={submit}
        vFoot={
          <>
            <Button sKind="plain" disabled={bBusy} onClick={back}>
              {t('back')}
            </Button>
            <Button type="submit" sKind={sMode === 'ALL' ? 'danger' : 'primary'} bBusy={bBusy} disabled={sCode.trim().toUpperCase() !== vProject.Code || !sPassword}>
              Restore
            </Button>
          </>
        }
      >
        {sMode === 'ALL' && <Notice sType="warn">{t('bkAllWarn', { date: formatDateTime(vItem.At) })}</Notice>}
        <Field sLabel={t('typeCode', { code: vProject.Code })} autoComplete="off" maxLength={20} disabled={bBusy} value={sCode} onChange={(e) => setCode(e.target.value)} />
        <Field sLabel={t('unPassword')} type="password" autoComplete="current-password" maxLength={128} disabled={bBusy} value={sPassword} onChange={(e) => setPassword(e.target.value)} />
        {bBusy && <Notice sType="info">{t('bkBusy')}</Notice>}
        <Notice>{sError}</Notice>
      </Modal>
    )
  return (
    <Modal
      sTitle={t('bkTitle', { code: vProject.Code, date: formatDateTime(vItem.At) })}
      onClose={onClose}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t(vPlan && isEmpty(vPlan, 'MISSING') && isEmpty(vPlan, 'ALL') ? 'close' : 'cancel')}
          </Button>
          <Button disabled={bNothing} onClick={() => setConfirm(true)}>
            {t('bkNext')}
          </Button>
        </>
      }
    >
      {!vPlan && !sError && <p className="text-muted">{t('bkChecking')}</p>}
      {vPlan && (
        <div className="grid gap-3" role="radiogroup" aria-label={t('bkHow')}>
          {['MISSING', 'ALL'].map((s) => (
            <label key={s} className="backup-mode">
              <input type="radio" name="restore" checked={sMode === s} onChange={() => setMode(s)} />
              <span className="min-w-0">
                <b>{t(s === 'ALL' ? 'bkAll' : 'bkMissing')}</b>
                {effects(s).filter(Boolean).map((x) => (
                  <small key={x}>{x}</small>
                ))}
              </span>
            </label>
          ))}
        </div>
      )}
      {vPicked?.Pictures > 0 && <Notice sType="warn">{t('bkLostPictures', { n: vPicked.Pictures })}</Notice>}
      {sMode === 'MISSING' && vPicked?.Blocked.Count > 0 && <Notice sType="warn">{line('bkBlocked', vPicked.Blocked)}</Notice>}
      {!bNothing && <p className="text-muted">{t('bkSafe')}</p>}
      <Notice>{sError}</Notice>
    </Modal>
  )
}

function isEmpty(vPlan, sMode) {
  const v = vPlan[sMode]
  return sMode === 'MISSING' ? !(v.Rows.Count || v.Logs.Count || v.Phases.Count || v.Master || v.PicturesBack) : !(v.Rows.Count || v.Changed.Count || v.Gone.Count || v.Other || v.PicturesBack)
}
