// =========================
// PENGATURAN NOTIFIKASI. Atas: saklar milik sendiri (semua user). Bawah, khusus Admin: kejadian apa yang dikabarkan dan ke role apa, di semua project.
// Tersimpan langsung.
// =========================
import { useEffect, useState } from 'react'
import { apiDelete, apiFetch, apiPost, apiPut } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, IconButton, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import ConfirmDialog from '../plan/ConfirmDialog.jsx'
import RuleDialog from './RuleDialog.jsx'
import { aROLES, ruleHint, ruleName } from './rules.js'

export default function NotifyPage() {
  const { t } = usePrefs()
  const { bAdmin } = useAuth()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [vData, setData] = useState(null)
  const [bAdd, setAdd] = useState(false)
  const [vDrop, setDrop] = useState(null)
  useEffect(() => {
    run(async () => setData(await apiFetch('/notifications/settings')))
  }, [run])

  const save = (fnSend) =>
    run(async () => {
      setData(await fnSend())
      toast(t('nsSaved'))
    })
  const flip = (v) => save(() => apiPut('/notifications/settings', { code: v.Code, on: !v.On }))
  const setRole = (v, sRole) => save(() => apiPut(`/notifications/rules/${v.Code}`, { roles: v.Roles.includes(sRole) ? v.Roles.filter((s) => s !== sRole) : [...v.Roles, sRole] }))

  return (
    <main className="page">
      <div>
        <h1 className="page-title">{t('nsTitle')}</h1>
        <p className="text-muted">{t('nsHint')}</p>
      </div>
      <Notice>{sError}</Notice>
      {!vData && !sError && <p className="text-muted">{t('loading')}</p>}
      {vData && (
        <section className="card overflow-hidden">
          <div className="ns-head">
            <div>
              <h2>{t('nsMine')}</h2>
              <p>{t('nsMineHint')}</p>
            </div>
          </div>
          {vData.Mine.map((v) => (
            <label key={v.Code} className="ns-row cursor-pointer">
              <span className="min-w-0 flex-1">
                <b className="block">{ruleName(t, v)}</b>
                <span className="text-muted">{t(v.Locked ? 'nsLocked' : ruleHint(v))}</span>
              </span>
              <input type="checkbox" role="switch" className="switch" checked={v.On} disabled={bBusy || v.Locked} onChange={() => flip(v)} />
            </label>
          ))}
          {!vData.Mine.length && <p className="ns-row text-muted">{t('nsNone')}</p>}
        </section>
      )}
      {vData && bAdmin && (
        <section className="card overflow-hidden">
          <div className="ns-head">
            <div className="min-w-0 flex-1 basis-60">
              <h2>{t('nsRules')}</h2>
              <p>{t('nsRulesHint')}</p>
            </div>
            <Button bSmall onClick={() => setAdd(true)}>
              <Icon sName="plus" />
              {t('nsAdd')}
            </Button>
          </div>
          {vData.Rules.map((v) => (
            <div key={v.Code} className="ns-row is-rule">
              <span className={`min-w-0 flex-1 basis-64 ${v.Custom ? 'max-md:pr-12' : ''}`}>
                <b className="block">{ruleName(t, v)}</b>
                <span className="text-muted">{t(ruleHint(v))}</span>
                {!v.Roles.length && <span className="chip chip-gray ml-2">{t('nsOff')}</span>}
              </span>
              <span className="ns-roles">
                {aROLES.map((s) => (
                  <label key={s} className="check">
                    <input type="checkbox" checked={v.Roles.includes(s)} disabled={bBusy} onChange={() => setRole(v, s)} />
                    {t(`nsRole${s}`)}
                  </label>
                ))}
              </span>
              <span className="ns-drop">{v.Custom && <IconButton sIcon="trash" sLabel={t('nsDelete', { name: ruleName(t, v) })} disabled={bBusy} onClick={() => setDrop(v)} />}</span>
            </div>
          ))}
        </section>
      )}
      {bAdd && <RuleDialog vChoices={vData.Choices} onSave={async (v) => {
            setData(await apiPost('/notifications/rules', v))
            toast(t('nsSaved'))
          }} onClose={() => setAdd(false)} />}
      {vDrop && (
        <ConfirmDialog sTitle={t('nsDeleteTitle')} sButton={t('delete')} onYes={() => save(() => apiDelete(`/notifications/rules/${vDrop.Code}`))} onClose={() => setDrop(null)}>
          <p>{t('nsDeleteText', { name: ruleName(t, vDrop) })}</p>
        </ConfirmDialog>
      )}
    </main>
  )
}
