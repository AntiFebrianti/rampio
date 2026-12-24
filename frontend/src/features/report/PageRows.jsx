// =========================
// FORMULIR SATU HALAMAN: Activity progress atau What we do next. Contoh slide-nya ada di atas dan langsung berubah.
// Baris dari Timeline: centang, Remarks, Next action. Tanggal dan statusnya hanya diubah di Timeline, supaya laporan dan Timeline selalu sama.
// Baris buatan sendiri: semua isinya bisa diisi. Hanya untuk laporan ini.
// =========================
import { Link, useOutletContext } from 'react-router-dom'
import Icon from '../../shared/Icon.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Field, Select } from '../../shared/ui.jsx'
import { vPAGE_NAMES } from './periodSlides.js'
import { autoRows, hideRow, isHidden, onPage, vSTATUS_TEXT } from './reportRows.js'
import { dayMonth } from './period.js'
import Slide from './Slide.jsx'

export default function PageRows({ sPage, vData, vContent, change, vPictures, aSlides, bShown, onShown, onClose }) {
  const { t } = usePrefs()
  const { vProject } = useOutletContext()
  const bNow = sPage === 'ACTIVITIES'
  const aRows = autoRows(vData)[bNow ? 'aNow' : 'aNext']
  const vRows = vContent.Rows ?? {}
  const aExtra = (vContent.Extra ?? []).filter((v) => onPage({ sPage: v.Page, sStatus: v.Status }, sPage))
  const setRow = (sKey, vNew) => change((v) => ({ ...v, Rows: { ...v.Rows, [sKey]: { ...v.Rows?.[sKey], ...vNew } } }))
  const setExtra = (sId, vNew) => change((v) => ({ ...v, Extra: v.Extra.map((x) => (x.Id === sId ? { ...x, ...vNew } : x)) }))
  const add = () =>
    change((v) => ({ ...v, Extra: [...(v.Extra ?? []), { Id: `x${Date.now()}`, Page: sPage, Name: '', Phase: '', Pic: '', Start: bNow ? vData.From : '', End: bNow ? vData.To : '', Status: bNow ? 'DONE' : 'UPCOMING', Progress: '', Remarks: '', NextAction: '' }] }))

  const notes = (sKey, v, fnSet) => (
    <>
      <div className="field">
        <label htmlFor={`rm-${sKey}`}>Remarks</label>
        <textarea id={`rm-${sKey}`} className="field-input" rows={4} maxLength={600} placeholder={t('repRemarksEx')} value={v?.Remarks ?? ''} onChange={(e) => fnSet({ Remarks: e.target.value })} />
      </div>
      {bNow && (
        <div className="field">
          <label htmlFor={`na-${sKey}`}>Next action</label>
          <textarea id={`na-${sKey}`} className="field-input" rows={4} maxLength={400} value={v?.NextAction ?? ''} onChange={(e) => fnSet({ NextAction: e.target.value })} />
        </div>
      )}
    </>
  )

  return (
    <Modal bWide sTitle={vPAGE_NAMES[sPage]} onClose={onClose} vFoot={<Button onClick={onClose}>{t('done')}</Button>}>
      <label className="check">
        <input type="checkbox" checked={bShown} onChange={onShown} />
        {t('repPageShow')}
      </label>
      {bShown && (
        <div className="report-peek">
          {aSlides.map((a, i) => (
            <Slide key={i} aShapes={a} sLabel={`${vPAGE_NAMES[sPage]} ${i + 1}`} vPictures={vPictures} />
          ))}
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <b className="min-w-0 flex-1">{t('repOwnRows', { n: aExtra.length })}</b>
        <Button bSmall sKind="plain" disabled={(vContent.Extra ?? []).length >= 60} onClick={add}>
          <Icon sName="plus" />
          {t('repExtraAdd')}
        </Button>
      </div>
      {aExtra.map((v) => (
        <div key={v.Id} className="report-row">
          <div className="is-full">
            <Field sLabel={t('repExtraName')} maxLength={200} value={v.Name} onChange={(e) => setExtra(v.Id, { Name: e.target.value })} />
          </div>
          <Field sLabel={t('repExtraPhase')} maxLength={100} value={v.Phase ?? ''} onChange={(e) => setExtra(v.Id, { Phase: e.target.value })} />
          <Field sLabel="PIC" maxLength={100} value={v.Pic} onChange={(e) => setExtra(v.Id, { Pic: e.target.value })} />
          <Field sLabel="Start date" type="date" max={v.End || undefined} value={v.Start} onChange={(e) => setExtra(v.Id, { Start: e.target.value })} />
          <Field sLabel="Due date" type="date" min={v.Start || undefined} aria-invalid={Boolean(v.End && v.Start > v.End)} sHint={v.End && v.Start > v.End ? t('repDueWrong') : undefined} value={v.End} onChange={(e) => setExtra(v.Id, { End: e.target.value })} />
          <Select sLabel="Status" value={v.Status} onChange={(e) => setExtra(v.Id, { Status: e.target.value })}>
            {Object.entries(vSTATUS_TEXT).map(([s, sText]) => (
              <option key={s} value={s}>
                {sText}
              </option>
            ))}
          </Select>
          <Field sLabel={t('repExtraDone')} inputMode="numeric" maxLength={2} disabled={v.Status === 'DONE'} value={v.Status === 'DONE' ? '100' : (v.Progress ?? '')} onChange={(e) => setExtra(v.Id, { Progress: e.target.value.replace(/\D/g, '') })} />
          {notes(v.Id, v, (vNew) => setExtra(v.Id, vNew))}
          <Button bSmall sKind="danger" className="justify-self-start" onClick={() => change((x) => ({ ...x, Extra: x.Extra.filter((y) => y.Id !== v.Id) }))}>
            {t('delete')}
          </Button>
        </div>
      ))}
      <div>
        <b>{t('repAutoRows', { n: aRows.length })}</b>
        <p className="field-hint">
          {t('repAutoHint')}{' '}
          <Link to={`/p/${vProject.Code}/timeline`} className="link">
            {t('openTimeline')}
          </Link>
        </p>
      </div>
      {aRows.map((v) => {
        const bHide = isHidden(vRows[v.sKey], sPage)
        return (
          <div key={v.sKey} className="report-row">
            <label className="check is-full">
              <input type="checkbox" checked={!bHide} onChange={() => setRow(v.sKey, hideRow(vRows[v.sKey], sPage, !bHide))} />
              <span className="min-w-0">
                <b className="break-words">{v.sName}</b>{' '}
                <span className="text-muted">{[v.sPhase, v.sEnd && `${dayMonth(v.sStart)} - ${dayMonth(v.sEnd)}`, vSTATUS_TEXT[v.sStatus]].filter(Boolean).join(', ')}</span>
              </span>
            </label>
            {!bHide && notes(v.sKey, vRows[v.sKey], (vNew) => setRow(v.sKey, vNew))}
          </div>
        )
      })}
    </Modal>
  )
}
