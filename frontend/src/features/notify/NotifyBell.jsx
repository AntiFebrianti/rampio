// =========================
// LONCENG NOTIFIKASI di sebelah tombol tema. Angkanya diperbarui tiap menit selama tab ini terlihat.
// Tiga baris dulu, bisa ditampilkan lebih banyak, dan bisa pindah halaman. Klik satu baris = ditandai dibaca dan halamannya dibuka.
// =========================
import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiFetch, apiPut } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { Button, IconButton, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import useOutside from '../../shared/useOutside.js'
import { vNOTICES } from './notices.js'

const nROWS = 3
const nEVERY = 60_000
const vFILTERS = { ALL: 'ntAll', UNREAD: 'ntUnread', READ: 'ntRead' }

export default function NotifyBell() {
  const { t } = usePrefs()
  const navigate = useNavigate()
  const { load: loadProjects } = useProjects()
  const vBox = useRef(null)
  const [bOpen, setOpen] = useState(false)
  const [nUnread, setUnread] = useState(0)
  const [sFilter, setFilter] = useState('ALL')
  const [iPage, setPage] = useState(0)
  const [nMore, setMore] = useState(0)
  const [vData, setData] = useState(null)
  const { sError, runLoad } = useAction()
  const iFrom = iPage * nROWS
  const close = useCallback(() => setOpen(false), [])
  useOutside(vBox, bOpen, close)

  useEffect(() => {
    const check = () => !document.hidden && apiFetch('/notifications/count').then((v) => setUnread(v.Unread), () => {}) // gagal sekali tidak mengganggu, dicoba lagi menit berikutnya
    check()
    const iTimer = setInterval(check, nEVERY)
    document.addEventListener('visibilitychange', check)
    return () => {
      clearInterval(iTimer)
      document.removeEventListener('visibilitychange', check)
    }
  }, [])

  const load = useCallback(
    () =>
      runLoad(async () => {
        const v = await apiFetch(`/notifications?filter=${sFilter}&offset=${iFrom}&limit=${Math.min(100, nROWS + nMore)}`)
        setData(v)
        setUnread(v.Unread)
        if (!v.Rows.length && iFrom) setPage(0) // halaman ini sudah kosong
      }),
    [runLoad, sFilter, iFrom, nMore],
  )
  useEffect(() => {
    if (bOpen) load()
  }, [bOpen, load])

  function goTo(pPage) {
    setPage(pPage)
    setMore(0)
  }

  const mark = (pIds, pRead = true) =>
    runLoad(async () => {
      setUnread((await apiPut('/notifications/read', { ids: pIds, read: pRead })).Unread)
      await load()
    })

  async function openRow(v) {
    close()
    if (!v.Read) mark([v.NotifId])
    if (vNOTICES[v.Type].bReload) await loadProjects() // project yang baru disetujui belum ada di daftar halaman ini
    navigate(vNOTICES[v.Type].link(v))
  }

  const nTotal = vData?.Total ?? 0
  const nPages = Math.max(1, Math.ceil(nTotal / nROWS))
  const nLeft = Math.min(nTotal - iFrom - (vData?.Rows.length ?? 0), 100 - nROWS - nMore)

  return (
    <div ref={vBox} className="relative">
      <IconButton sIcon="bell" sLabel={nUnread ? t('ntCount', { n: nUnread }) : t('ntTitle')} aria-haspopup="dialog" aria-expanded={bOpen} onClick={() => setOpen((b) => !b)} />
      {nUnread > 0 && (
        <span className="notify-badge" aria-hidden="true">
          {nUnread > 99 ? '99+' : nUnread}
        </span>
      )}
      {bOpen && (
        <section role="dialog" aria-label={t('ntTitle')} className="notify">
          <div className="notify-head">
            <h2 className="mr-auto text-base font-bold">{t('ntTitle')}</h2>
            {nUnread > 0 && (
              <button type="button" className="link" onClick={() => mark(null)}>
                {t('ntMarkAll')}
              </button>
            )}
            <IconButton sIcon="gear" sLabel={t('nsTitle')} onClick={() => {
                close()
                navigate('/notifications')
              }} />
          </div>
          <div className="px-4 pb-3">
            <div className="segmented">
              {Object.entries(vFILTERS).map(([s, sName]) => (
                <button key={s} type="button" aria-pressed={sFilter === s} onClick={() => {
                    setFilter(s)
                    goTo(0)
                  }}>
                  {t(sName)}
                </button>
              ))}
            </div>
          </div>
          {sError && <div className="px-4 pb-3"><Notice>{sError}</Notice></div>}
          <ul className="notify-list">
            {vData?.Rows.filter((v) => vNOTICES[v.Type]).map((v) => {
              const vLook = vNOTICES[v.Type]
              return (
                <li key={v.NotifId} className={v.Read ? '' : 'is-new'}>
                  <button type="button" className="notify-row" onClick={() => openRow(v)}>
                    <span className={`notify-icon chip-${vLook.sColor ?? vLook.color(v)}`}>
                      <Icon sName={vLook.sIcon} />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="notify-text">{vLook.text(t, v)}</span>
                      <span className={`notify-sub ${vLook.bWrap ? 'is-long' : ''}`}>{vLook.sub(t, v)}</span>
                      <span className="notify-sub">{[v.Project, formatDateTime(v.At)].filter(Boolean).join(' · ')}</span>
                    </span>
                  </button>
                  <button type="button" className="notify-dot" aria-label={t(v.Read ? 'ntSetUnread' : 'ntSetRead')} title={t(v.Read ? 'ntSetUnread' : 'ntSetRead')} onClick={() => mark([v.NotifId], !v.Read)}>
                    <i />
                  </button>
                </li>
              )
            })}
          </ul>
          {vData && !nTotal && <p className="px-4 pb-5 text-muted">{t(sFilter === 'UNREAD' ? 'ntNoneNew' : 'ntNone')}</p>}
          {!vData && !sError && <p className="px-4 pb-5 text-muted">{t('loading')}</p>}
          {nTotal > nROWS && (
            <div className="notify-foot">
              <span className="mr-auto flex gap-3">
                {nLeft > 0 && (
                  <button type="button" className="link" onClick={() => setMore(nMore + nROWS)}>
                    {t('showMore', { n: Math.min(nLeft, nROWS) })}
                  </button>
                )}
                {nMore > 0 && (
                  <button type="button" className="link" onClick={() => setMore(0)}>
                    {t('showLess')}
                  </button>
                )}
              </span>
              <Button bSmall sKind="plain" aria-label={t('previous')} title={t('previous')} disabled={!iPage} onClick={() => goTo(iPage - 1)}>
                <Icon sName="down" className="icon rotate-90" />
              </Button>
              {iPage + 1} / {nPages}
              <Button bSmall sKind="plain" aria-label={t('next')} title={t('next')} disabled={iPage + 1 >= nPages} onClick={() => goTo(iPage + 1)}>
                <Icon sName="down" className="icon -rotate-90" />
              </Button>
            </div>
          )}
        </section>
      )}
    </div>
  )
}
