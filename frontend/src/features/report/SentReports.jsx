// Laporan yang sudah ditandai terkirim. Yang tampil adalah salinan persis saat dikirim, bukan dibuat ulang dari data sekarang.
import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { apiFetch } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import DataTable from '../../shared/table/DataTable.jsx'
import useTable from '../../shared/table/useTable.js'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import Icon from '../../shared/Icon.jsx'
import { vTITLES } from './period.js'
import { pictureIds, usePictures } from './pictures.js'
import Slide from './Slide.jsx'
import SlideActions from './SlideActions.jsx'

export default function SentReports({ sPath, vInfo }) {
  const { t } = usePrefs()
  const { vProject } = useOutletContext()
  const { bBusy, sError, run } = useAction()
  const [vOpen, setOpen] = useState(null)
  const { vPictures, bReady } = usePictures(vProject.ProjectId, vOpen ? pictureIds(vOpen.Slides) : [])
  const aColumns = [
    { sKey: 'Type', sLabel: t('repType'), get: (v) => vTITLES[v.Type] },
    { sKey: 'Period', sLabel: t('repPeriod'), get: (v) => `${v.From} - ${v.To}` },
    { sKey: 'Rev', sLabel: 'Rev', get: (v) => (v.Rev ? `Rev ${v.Rev}` : '-') },
    { sKey: 'Name', sLabel: t('repFile'), get: (v) => v.Name },
    { sKey: 'SentBy', sLabel: t('repSentBy'), get: (v) => v.SentBy },
    { sKey: 'SentAt', sLabel: t('time'), get: (v) => formatDateTime(v.SentAt) },
    {
      sKey: 'Open', sLabel: '', bPlain: true, get: () => '',
      render: (v) => (
        <Button bSmall sKind="plain" disabled={bBusy} onClick={() => run(async () => setOpen(await apiFetch(`${sPath}/sent/${v.ReportId}`)))}>
          {t('open')}
        </Button>
      ),
    },
  ]
  const vTable = useTable(vInfo.Sent, aColumns)

  if (vOpen)
    return (
      <>
        <div className="flex flex-wrap items-center gap-3">
          <Button sKind="plain" onClick={() => setOpen(null)}>
            {t('back')}
          </Button>
          <div className="min-w-0">
            <b className="block break-words">{vOpen.Name}</b>
            <span className="text-muted">
              <Icon sName="lock" className="icon inline-block align-[-3px]" /> {t('repSentInfo', { name: vOpen.SentBy, time: formatDateTime(vOpen.SentAt) })}
            </span>
          </div>
          <div className="page-actions">
            <SlideActions aSlides={vOpen.Slides} sName={vOpen.Name} {...{ vPictures, bReady }} />
          </div>
        </div>
        <div className="report-list">
          {vOpen.Slides.map((a, i) => (
            <Slide key={i} aShapes={a} sLabel={`${vOpen.Name} ${i + 1} / ${vOpen.Slides.length}`} vPictures={vPictures} />
          ))}
        </div>
      </>
    )
  return (
    <>
      <Notice>{sError}</Notice>
      <DataTable vTable={vTable} aColumns={aColumns} rowKey={(v) => v.ReportId} sEmpty={t('repNoneSent')} />
    </>
  )
}
