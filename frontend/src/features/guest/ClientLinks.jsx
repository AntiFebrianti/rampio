// =========================
// LINK CLIENT di Properties (Admin & Manage): daftar link, siapa yang memakainya, salin, ubah, dan matikan
// =========================
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import { formatDate, formatDateTime } from '../../shared/format.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import LinkDialog from './LinkDialog.jsx'

const urlOf = (v) => `${location.origin}/g/${v.LinkId}-${v.Key}`
const bLOCAL = ['localhost', '127.0.0.1'].includes(location.hostname)

export default function ClientLinks({ vProject, aLogs }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { sError, runLoad } = useAction()
  const [aLinks, setLinks] = useState(null)
  const [vDialog, setDialog] = useState(null) // { vLink } link yang diubah, kosong = baru
  const [iManual, setManual] = useState(null) // browser menolak menyalin: alamatnya ditampilkan
  const sPath = `/projects/${vProject.ProjectId}/links`

  useEffect(() => {
    runLoad(async () => setLinks(await apiFetch(sPath)))
  }, [runLoad, sPath])

  async function copy(v) {
    try {
      await navigator.clipboard.writeText(urlOf(v))
      setManual(null)
      toast(t('linkCopied', { label: v.Label }))
    } catch {
      setManual(v.LinkId)
    }
  }

  return (
    <section className="card">
      <div className="links-head">
        <div className="min-w-0 flex-1">
          <h2 className="text-lg font-bold">{t('linkTitle')}</h2>
          <p className="text-muted">{t('linkHint')}</p>
        </div>
        <Button sKind="plain" disabled={!aLinks} onClick={() => setDialog({})}>
          <Icon sName="plus" />
          {t('linkNew')}
        </Button>
      </div>
      {(sError || (bLOCAL && aLinks?.length > 0)) && (
        <div className="grid gap-2 px-5 pb-4">
          <Notice>{sError}</Notice>
          {bLOCAL && <Notice sType="info">{t('linkLocal')}</Notice>}
        </div>
      )}
      {aLinks?.map((v) => (
        <div key={v.LinkId} className="link-row">
          <div className="min-w-0 flex-1 basis-60">
            <b className="break-words">{v.Label}</b>{' '}
            <span className={`chip chip-${v.Access === 'EDIT' ? 'blue' : 'gray'}`}>{v.Access === 'EDIT' ? 'Edit' : 'View'}</span>{' '}
            <span className={`chip chip-${v.Mode === 'PEOPLE' ? 'green' : 'orange'}`}>{v.Mode === 'PEOPLE' ? t('linkPeople', { n: v.People.length }) : t('linkWhoANYONE')}</span>{' '}
            {v.Expired && <span className="chip chip-red">{t('linkExpired')}</span>}
            <p className="text-muted">
              {v.Logs.map((s) => aLogs.find((x) => x.Code === s)?.Name ?? s).join(', ')} · {t(v.Expired ? 'linkEnded' : 'linkUntil', { date: formatDate(v.ExpiresAt) })}
            </p>
            <p className="text-muted">{v.LastUsed ? t('linkUsed', { date: formatDateTime(v.LastUsed), names: v.Names.join(', ') }) : t('linkUnused')}</p>
            {iManual === v.LinkId && <input className="field-input mt-2" readOnly aria-label={t('linkCopy')} value={urlOf(v)} onFocus={(e) => e.target.select()} autoFocus />}
          </div>
          <Button sKind="plain" bSmall disabled={v.Expired} onClick={() => copy(v)}>
            <Icon sName="copy" />
            {t('linkCopy')}
          </Button>
          <Button sKind="plain" bSmall onClick={() => setDialog({ vLink: v })}>
            {t('linkEdit')}
          </Button>
        </div>
      ))}
      {vDialog && (
        <LinkDialog
          sPath={sPath}
          vLink={vDialog.vLink}
          aLogs={aLogs}
          aOthers={aLinks.filter((v) => v.LinkId !== vDialog.vLink?.LinkId && !v.Expired)}
          onSaved={(a, bNew) => {
            setLinks(a)
            setDialog(null)
            if (bNew) copy(a.at(-1))
          }}
          onClose={() => setDialog(null)}
        />
      )}
    </section>
  )
}
