// =========================
// ISI SATU LAPORAN: pilihan dan tulisan tim di kiri, slide-nya langsung di kanan. Tersimpan sendiri sebagai konsep (useDraft.js).
// Tandai terkirim = slide disimpan persis seperti yang terlihat. Mengirim lagi periode yang sama menjadi Rev 1, 2, dan seterusnya.
// =========================
import { useDeferredValue, useMemo, useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Field, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import ConfirmDialog from '../plan/ConfirmDialog.jsx'
import { shortDate } from '../plan/workdays.js'
import { LateNotice } from './notices.jsx'
import { vTEMPLATES } from './themes.js'
import { aPAGES, defaultOptions, defaultPages, periodSlides, reportName, vPAGE_NAMES } from './periodSlides.js'
import { pictureIds, usePictures } from './pictures.js'
import { autoRag, autoSummary, gapOf, gapText, reportRows, vRAG } from './reportRows.js'
import PageRows from './PageRows.jsx'
import Slide from './Slide.jsx'
import SlideActions from './SlideActions.jsx'
import useDraft from './useDraft.js'

// Laporan baru memakai pilihan terakhir. Pilihan halaman hanya dibawa dari jenis laporan yang sama.
// Template yang disembunyikan Admin diganti dengan yang pertama tampil. Perbaikan laporan terkirim tetap memakai template aslinya.
const usable = (vData, vInfo) => Object.keys(vTEMPLATES).filter((s) => vInfo.Templates.includes(s) || vData.SentTemplates.includes(s))
function firstContent(vData, vInfo) {
  const v = lastContent(vData, vInfo.LastOptions)
  const aUse = usable(vData, vInfo)
  const bNew = !vData.Content && !vInfo.Templates.includes(v.Options.Template)
  return aUse.includes(v.Options.Template) && !bNew ? v : { ...v, Options: { ...v.Options, Template: vData.SentTemplates[0] ?? vInfo.Templates[0] } }
}
function lastContent(vData, vLast) {
  if (vData.Content) return { ...vData.Content, Options: { ...defaultOptions(vData.Type), ...vData.Content.Options } }
  const vNew = defaultOptions(vData.Type)
  if (!vLast) return { Options: vNew }
  const { Template, Pic, Quote, QuoteBy, Type, Size, Pages } = { ...vNew, ...vLast }
  return { Options: { ...vNew, Template, Pic, Quote, QuoteBy, ...(Type === vData.Type && { Size, Pages }) } }
}

export default function PeriodReport({ sPath, vData, vInfo, setInfo, vProject, onReload }) {
  const { t, sLang } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [bAsk, setAsk] = useState(false)
  const [sFill, setFill] = useState('') // halaman yang formulirnya sedang dibuka
  const bEdit = vProject.Access !== 'VIEW'
  const vKey = { type: vData.Type, from: vData.From, to: vData.To }
  const { vContent, change, sState, flush, isSaved } = useDraft(sPath, vKey, () => firstContent(vData, vInfo), vData.Ver)
  const { Options } = vContent
  const set = (vNew) => change((v) => ({ ...v, ...vNew }))
  const setOption = (vNew) => change((v) => ({ ...v, Options: { ...v.Options, ...vNew } }))

  const nRev = vData.Sent.length
  const bBefore = vData.To < vData.Plan.Settings.Start
  const vLater = useDeferredValue(vContent) // mengetik tetap lancar walaupun slide-nya banyak
  const vArgs = { vData, vProject, vImages: vInfo.Images, nMeetingDay: vInfo.MeetingDay, sNow: vInfo.Today, nRev }
  const make = (v) => periodSlides({ ...vArgs, vContent: v })
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const aSlides = useMemo(() => make(vLater), [vData, vLater, vInfo, vProject, nRev])
  const { vPictures, bReady } = usePictures(vProject.ProjectId, pictureIds(aSlides))
  const sName = reportName(vArgs)
  const aPages = Options.Pages ?? defaultPages(vData.Type, Options.Size)
  const sAuto = autoRag(vData)
  const vRows = useMemo(() => reportRows(vData, vContent), [vData, vContent])
  const togglePage = (s) => setOption({ Pages: aPages.includes(s) ? aPages.filter((x) => x !== s) : [...aPages, s] })
  const bNoReason = Boolean(vContent.Rag) && !vContent.RagReason?.trim()

  const send = () =>
    run(async () => {
      await flush()
      if (!isSaved()) return // pesannya sudah tampil di sebelah tombol
      setInfo(await apiPost(`${sPath}/send`, { ...vKey, content: vContent, slides: make(vContent), name: sName, rev: nRev }))
      toast(t('repSentOk', { name: sName }))
      onReload()
    })

  return (
    <>
      <div className="report-bar">
        <div className="min-w-0">
          <b className="block break-words">{sName}</b>
          <span className={['', 'WAIT', 'SAVED'].includes(sState) ? 'text-muted' : 'text-danger'} role="status">
            {sState === 'WAIT' ? t('repSaving') : sState === 'SAVED' ? t('repSaved') : sState || (vData.DraftBy ? t('repDraftBy', { name: vData.DraftBy }) : t('repDraftNew'))}
          </span>
          {!['', 'WAIT', 'SAVED'].includes(sState) && (
            <button type="button" className="link ml-2" onClick={onReload}>
              {t('repReload')}
            </button>
          )}
        </div>
        <div className="page-actions">
          <SlideActions {...{ aSlides, sName, vPictures, bReady }} />
          {bEdit && (
            <Button bBusy={bBusy} disabled={bNoReason || !bReady} onClick={() => setAsk(true)}>
              <Icon sName="lock" />
              {t(nRev ? 'repSendRev' : 'repSend', { n: nRev })}
            </Button>
          )}
        </div>
      </div>
      <Notice>{sError}</Notice>
      <LateNotice vPlan={vData.Plan} />
      {nRev > 0 && <Notice sType="info">{t('repAlready', { name: vData.Sent.at(-1).SentBy, time: formatDateTime(vData.Sent.at(-1).SentAt), n: nRev })}</Notice>}
      {bBefore && <Notice sType="warn">{t('repBefore', { date: shortDate(vData.Plan.Settings.Start, sLang, true) })}</Notice>}
      {vData.NoRecord && !bBefore && <Notice sType="warn">{vData.FirstRecord ? t('repNoRecord', { date: shortDate(vData.FirstRecord, sLang, true) }) : t('repNoRecordYet')}</Notice>}
      {vData.RecordDay && <Notice sType="info">{t('repRecord', { date: shortDate(vData.RecordDay, sLang, true) })}</Notice>}
      {!vData.Plan.Settings.Client && <Notice sType="warn">{t('noClient')}</Notice>}

      <div className="report-work">
        <fieldset className="report-form" disabled={!bEdit}>
          <section className="card">
            <Select sLabel="Template" value={Options.Template} onChange={(e) => setOption({ Template: e.target.value })}>
              {usable(vData, vInfo).map((s) => (
                <option key={s} value={s}>
                  {vTEMPLATES[s]}
                </option>
              ))}
            </Select>
            {Options.Template === 'PHOTO' && !vInfo.Images.COVER_PHOTO && <p className="field-hint">{t('repNoCover')}</p>}
            <div className="segmented" role="group" aria-label={t('reportSize')}>
              {['SUMMARY', 'DETAIL'].map((s) => (
                <button key={s} type="button" aria-pressed={Options.Size === s} onClick={() => setOption({ Size: s, Pages: null })}>
                  {s === 'DETAIL' ? 'Detail' : 'Summary'}
                </button>
              ))}
            </div>
            <div className="report-checks">
              {aPAGES.map((s) => (
                <label key={s} className="check">
                  <input type="checkbox" checked={aPages.includes(s)} onChange={() => togglePage(s)} />
                  {vPAGE_NAMES[s]}
                </label>
              ))}
              <label className="check">
                <input type="checkbox" checked={Options.Pic} onChange={(e) => setOption({ Pic: e.target.checked })} />
                {t('showPic')}
              </label>
            </div>
          </section>

          <section className="card">
            <b>{t('repRows')}</b>
            <p className="field-hint">{t('repRowsHint')}</p>
            {[['ACTIVITIES', vRows.aNow], ['NEXT', vRows.aNext]].map(([s, a]) => (
              <div key={s} className="report-fill">
                <span className="min-w-0 flex-1">
                  <b className="block">{vPAGE_NAMES[s]}</b>
                  <span className="text-muted">{aPages.includes(s) ? t('repRowCount', { n: a.length }) : t('repPageOff')}</span>
                </span>
                <Button bSmall sKind="plain" onClick={() => setFill(s)}>
                  <Icon sName="edit" />
                  {t('repFill')}
                </Button>
              </div>
            ))}
          </section>

          <section className="card">
            <Select sLabel={t('repLight')} sHint={vContent.Rag ? undefined : t('repLightHint')} value={vContent.Rag ?? ''} onChange={(e) => set({ Rag: e.target.value })}>
              <option value="">{t('repLightAuto', { light: vRAG[sAuto], gap: gapText(gapOf(vData)) })}</option>
              {Object.entries(vRAG).map(([s, sText]) => (
                <option key={s} value={s}>
                  {sText}
                </option>
              ))}
            </Select>
            {vContent.Rag && <Field sLabel={t('repReason')} sHint={bNoReason ? t('repReasonHint') : undefined} maxLength={160} value={vContent.RagReason ?? ''} onChange={(e) => set({ RagReason: e.target.value })} />}
            <div className="field">
              <label htmlFor="rep-summary">{t('repSummary')}</label>
              <textarea id="rep-summary" className="field-input" rows={6} maxLength={700} value={vContent.Summary ?? autoSummary(vData)} onChange={(e) => set({ Summary: e.target.value })} />
              {typeof vContent.Summary === 'string' && (
                <button type="button" className="link justify-self-start" onClick={() => set({ Summary: null })}>
                  {t('repSummaryAuto')}
                </button>
              )}
            </div>
          </section>

          <details className="card">
            <summary>Thank You</summary>
            <div className="field">
              <label htmlFor="rep-quote">{t('repQuote')}</label>
              <textarea id="rep-quote" className="field-input" rows={3} maxLength={200} value={Options.Quote} onChange={(e) => setOption({ Quote: e.target.value })} />
              <p className="field-hint">{t('repQuoteHint')}</p>
            </div>
            <Field sLabel={t('repQuoteBy')} maxLength={60} value={Options.QuoteBy} onChange={(e) => setOption({ QuoteBy: e.target.value })} />
          </details>
        </fieldset>

        <div className="report-list">
          {aSlides.map((a, i) => (
            <Slide key={i} aShapes={a} sLabel={`${sName} ${i + 1} / ${aSlides.length}`} vPictures={vPictures} />
          ))}
        </div>
      </div>
      {sFill && (
        <PageRows key={sFill} sPage={sFill} {...{ vData, vContent, change, vPictures }} bShown={aPages.includes(sFill)} onShown={() => togglePage(sFill)} aSlides={make({ ...vLater, Options: { ...vLater.Options, Pages: [sFill] } }).slice(1, -1)} onClose={() => setFill('')} />
      )}
      {bAsk && (
        <ConfirmDialog sTitle={t(nRev ? 'repSendRev' : 'repSend', { n: nRev })} sButton={t(nRev ? 'repSendRev' : 'repSend', { n: nRev })} onYes={send} onClose={() => setAsk(false)}>
          <p>{t('repSendAsk')}</p>
          <p className="text-muted">{t('repSendAskHint')}</p>
        </ConfirmDialog>
      )}
    </>
  )
}
