// =========================
// USAGE (Admin): seberapa penuh MongoDB dan Cloudinary, dan project mana yang paling banyak memakainya.
// Hijau = lega, kuning = mulai rencanakan, merah = segera kosongkan. Batasnya dari server (backend/services/usage/usage_service.py).
// =========================
import { useEffect, useMemo, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import { formatDateTime, formatSize } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import DataTable from '../../shared/table/DataTable.jsx'
import useTable from '../../shared/table/useTable.js'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'

const vCHIP = { GREEN: 'chip-green', YELLOW: 'chip-yellow', RED: 'chip-red' }
const nROUND = 2 * Math.PI * 42

function Donut({ vPart, sLabel }) {
  return (
    <div className={`usage-donut is-${vPart.Level.toLowerCase()}`} role="img" aria-label={sLabel}>
      <svg viewBox="0 0 100 100" className="size-full -rotate-90">
        <circle cx="50" cy="50" r="42" />
        {vPart.Percent > 0 && <circle cx="50" cy="50" r="42" className="is-used" strokeDasharray={`${Math.max(0.02, Math.min(1, vPart.Percent / 100)) * nROUND} ${nROUND}`} />}
      </svg>
      <b>{vPart.Percent.toLocaleString('id-ID')}%</b>
    </div>
  )
}

function Card({ sTitle, sHint, vPart, sUsed, sFree, sOff, aRows, children }) {
  const { t } = usePrefs()
  const bOn = vPart.State === 'ON'
  return (
    <section className="card usage-card">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="mr-auto text-lg font-bold">{sTitle}</h2>
        <span className={`chip ${bOn ? vCHIP[vPart.Level] : 'chip-gray'}`}>{t(bOn ? `usLevel${vPart.Level}` : `us${vPart.State}`)}</span>
      </div>
      <p className="text-muted">{sHint}</p>
      {bOn ? (
        <>
          <div className="flex flex-wrap items-center gap-5">
            <Donut vPart={vPart} sLabel={`${sTitle}: ${sUsed}`} />
            <div className="min-w-0 flex-1 basis-40">
              <p className="text-lg font-bold">{sUsed}</p>
              <p className="text-muted">{sFree}</p>
            </div>
          </div>
          <dl className="usage-parts">
            {aRows.map((v) => (
              <div key={v.sName}>
                <dt>{v.sName}</dt>
                <dd>{v.sValue}</dd>
              </div>
            ))}
          </dl>
          {children}
        </>
      ) : (
        <Notice sType="info">{sOff}</Notice>
      )}
    </section>
  )
}

export default function UsagePage() {
  const { t } = usePrefs()
  const [vData, setData] = useState(null)
  const [nTurn, setTurn] = useState(0)
  const { bBusy, sError, run } = useAction()
  useEffect(() => {
    run(async () => setData(await apiFetch('/usage')))
  }, [run, nTurn])

  const aColumns = useMemo(() => {
    // Di HP judul kolom tidak tampil, jadi namanya ikut di depan angkanya
    const number = (sKey, sLabel, fnShow = String) => ({ sKey, sLabel, bNoFilter: true, get: (v) => String(v[sKey]), render: (v) => <><span className="text-muted md:hidden">{sLabel}: </span>{fnShow(v[sKey])}</> })
    return [
      { sKey: 'Code', sLabel: 'ID', sClass: 'font-semibold', get: (v) => v.Code },
      { sKey: 'Name', sLabel: 'Project', get: (v) => v.Name, render: (v) => <>{v.Name} {v.Trash && <span className="chip chip-gray">{t('usTrash')}</span>}</> },
      number('Rows', t('usRows')),
      number('Pictures', t('usPictures')),
      number('PictureSize', t('usPicSize'), formatSize),
      number('Edits', 'History'),
    ]
  }, [t])
  const aProjects = useMemo(() => [...(vData?.Projects ?? [])].sort((a, b) => b.PictureSize - a.PictureSize || b.Rows - a.Rows), [vData])
  const vTable = useTable(aProjects, aColumns)
  const vMongo = vData?.Mongo
  const vCloud = vData?.Cloudinary
  const credits = (n) => Number(n.toFixed(2)).toLocaleString('id-ID')
  const partName = (v) => (v.Key === 'DATABASE' ? t('usDatabase', { name: v.Name }) : t(`usPart${v.Key}`))

  return (
    <main className="page">
      <div className="page-head">
        <div className="min-w-0 flex-1">
          <h1 className="page-title">Usage</h1>
          <p className="text-muted">{t('usHint')}</p>
        </div>
        <Button sKind="plain" bBusy={bBusy} onClick={() => setTurn((n) => n + 1)}>
          {t('usRefresh')}
        </Button>
      </div>
      <Notice>{sError}</Notice>
      {!vData && !sError && <p className="text-muted">{t('loading')}</p>}
      {vData && (
        <>
          <div className="grid items-start gap-4 lg:grid-cols-2">
            <Card sTitle="MongoDB" sHint={t('usMongoHint')} vPart={vMongo} sOff={t('usMongoOff')}
              sUsed={vMongo.State === 'ON' && t('usOf', { a: formatSize(vMongo.Used), b: formatSize(vMongo.Max) })} sFree={vMongo.State === 'ON' && t('usFree', { n: formatSize(Math.max(0, vMongo.Max - vMongo.Used)) })}
              aRows={(vMongo.Parts ?? []).map((v) => ({ sName: partName(v), sValue: formatSize(v.Size) }))} />
            <Card sTitle="Cloudinary" sHint={t('usCloudHint')} vPart={vCloud} sOff={t({ NONE: 'usCloudNone', S3: 'usCloudS3' }[vCloud.State] ?? 'usCloudOff')}
              sUsed={vCloud.State === 'ON' && t('usOf', { a: credits(vCloud.Used), b: t('usCredits', { n: credits(vCloud.Max) }) })} sFree={vCloud.State === 'ON' && t('usFree', { n: t('usCredits', { n: credits(Math.max(0, vCloud.Max - vCloud.Used)) }) })}
              aRows={(vCloud.Parts ?? []).map((v) => ({ sName: partName(v), sValue: `${v.Key === 'TRANSFORM' ? v.Count.toLocaleString('id-ID') : formatSize(v.Size)} · ${t('usCredits', { n: credits(v.Credits) })}` }))}>
              <p className="field-hint">{t('usCreditHint', { n: (vCloud.Resources ?? 0).toLocaleString('id-ID') })}</p>
            </Card>
          </div>
          <p className="text-muted">{t('usLevels', { a: vData.Yellow, y: vData.Yellow, b: vData.Red })} {t('usVercel')}</p>
          <h2 className="mt-2 text-lg font-bold">{t('usPerProject')}</h2>
          <DataTable vTable={vTable} aColumns={aColumns} rowKey={(v) => v.ProjectId} />
          <p className="text-muted">{t('usAt', { at: formatDateTime(vData.At) })}</p>
        </>
      )}
    </main>
  )
}
