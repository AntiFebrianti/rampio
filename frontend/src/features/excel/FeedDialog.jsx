// =========================
// SYNC OTOMATIS satu log ke Excel atau Google Sheets (Admin & Manage). Ganti dan Matikan harus diklik dua kali.
// =========================
import { useEffect, useState } from 'react'
import { apiDelete, apiFetch, apiPost } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import Icon from '../../shared/Icon.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { excelCode, sheetsCode } from './feedCode.js'

const vSTEPS = { EXCEL: ['feedX1', 'feedX2', 'feedX3', 'feedX4', 'feedX5'], SHEETS: ['feedG1', 'feedG2', 'feedG3'] }
const bLOCAL = ['localhost', '127.0.0.1'].includes(location.hostname)

export default function FeedDialog({ sPath, sLogName, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run, runLoad } = useAction()
  const [vFeed, setFeed] = useState(null)
  const [sApp, setApp] = useState('EXCEL')
  const [sAsk, setAsk] = useState('') // RENEW | CLOSE, menunggu klik kedua
  const sUrl = location.origin + (vFeed?.Path ?? '')
  const sCode = vFeed?.Path ? (sApp === 'EXCEL' ? excelCode(sUrl, vFeed) : sheetsCode(sUrl)) : ''

  useEffect(() => {
    runLoad(async () => setFeed(await apiFetch(`${sPath}/feed`)))
  }, [runLoad, sPath])

  const create = () => run(async () => setFeed(await apiPost(`${sPath}/feed`)))
  const danger = (pAction) =>
    sAsk !== pAction
      ? setAsk(pAction)
      : run(async () => {
          setFeed(await (pAction === 'CLOSE' ? apiDelete(`${sPath}/feed`) : apiPost(`${sPath}/feed`)))
          setAsk('')
          toast(t(pAction === 'CLOSE' ? 'feedClosed' : 'feedRenewed'))
        })

  async function copy() {
    try {
      await navigator.clipboard.writeText(sCode)
      toast(t('feedCopied'))
    } catch {
      toast(t('feedCopySelf'), 'warn')
    }
  }

  return (
    <Modal
      sTitle={t('feedTitle', { log: sLogName })}
      bWide
      onClose={onClose}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('close')}
          </Button>
          {vFeed && !vFeed.Path && (
            <Button bBusy={bBusy} onClick={create}>
              {t('feedCreate')}
            </Button>
          )}
        </>
      }
    >
      <p>{t('feedIntro')}</p>
      <Notice sType="info">{t('feedRisk')}</Notice>
      {!vFeed && !sError && <p className="text-muted">{t('loading')}</p>}
      {vFeed?.Path && (
        <>
          {bLOCAL && <Notice sType="info">{t('feedLocal')}</Notice>}
          <div>
            <div className="segmented" role="group" aria-label={t('feedApp')}>
              {Object.entries({ EXCEL: 'Excel', SHEETS: 'Google Sheets' }).map(([s, sName]) => (
                <button key={s} type="button" aria-pressed={sApp === s} onClick={() => setApp(s)}>
                  {sName}
                </button>
              ))}
            </div>
          </div>
          <div className="grid gap-2">
            <textarea className="field-input feed-code" readOnly aria-label={t('feedCopy')} rows={sApp === 'EXCEL' ? 6 : 3} value={sCode} onFocus={(e) => e.target.select()} />
            <Button sKind="plain" bSmall className="w-fit" onClick={copy}>
              <Icon sName="copy" />
              {t('feedCopy')}
            </Button>
          </div>
          <ol className="feed-steps">
            {vSTEPS[sApp].map((s) => (
              <li key={s}>{t(s)}</li>
            ))}
          </ol>
          <p className="text-muted">{t(sApp === 'EXCEL' ? 'feedXNote' : 'feedGNote')}</p>
          <div className="grid gap-2 border-t border-line pt-4">
            <p className="text-muted">
              {vFeed.LastUsed ? t('feedUsed', { date: formatDateTime(vFeed.LastUsed) }) : t('feedUnused')} {t('feedLeak')}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button sKind="danger" bSmall disabled={bBusy} onClick={() => danger('RENEW')}>
                {t(sAsk === 'RENEW' ? 'linkSure' : 'feedRenew')}
              </Button>
              <Button sKind="danger" bSmall disabled={bBusy} onClick={() => danger('CLOSE')}>
                {t(sAsk === 'CLOSE' ? 'linkSure' : 'feedClose')}
              </Button>
            </div>
          </div>
        </>
      )}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
