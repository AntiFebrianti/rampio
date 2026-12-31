// =========================
// TABEL TRASH, dipakai Trash project dan Trash semua project. Tabelnya sama dengan tabel lain: cari, filter, urutan, dan halaman.
// Pilihan dikosongkan setiap kali pencarian atau filter berubah, supaya data yang tidak terlihat tidak ikut terhapus.
// =========================
import { useMemo, useState } from 'react'
import { apiPost } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import DataTable from '../../shared/table/DataTable.jsx'
import useTable from '../../shared/table/useTable.js'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { number } from '../backup/columns.jsx'
import PurgeDialog from './PurgeDialog.jsx'

const nSOON = 3 // hari
const nPACK = 50 // per permintaan
const isProject = (v) => v.Key[0] === 'P' // bukan dari Type: sebuah log bisa saja bernama "Project"
const keyOf = (v) => `${v.ProjectId}:${v.Key}` // nomor data bisa sama di dua project

function packs(aItems) {
  const aProjects = [...new Set(aItems.map((v) => v.ProjectId))]
  return aProjects.flatMap((iProject) => {
    const a = aItems.filter((v) => v.ProjectId === iProject)
    return Array.from({ length: Math.ceil(a.length / nPACK) }, (_, i) => ({ iProject, aKeys: a.slice(i * nPACK, (i + 1) * nPACK).map((v) => v.Key) }))
  })
}

export default function TrashTable({ aItems, bAll, canPurge, sName, onChanged }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run } = useAction()
  const [vPicked, setPicked] = useState({ sView: '', aKeys: [] })
  const [aPurge, setPurge] = useState(null) // yang akan dihapus permanen
  const [aFailed, setFailed] = useState([])

  const aColumns = useMemo(
    () => [
      ...(bAll ? [{ sKey: 'Project', sLabel: 'Project', sClass: 'font-semibold', get: (v) => v.Project }] : []),
      { sKey: 'Type', sLabel: 'Type', get: (v) => v.Type },
      { sKey: 'Id', sLabel: 'ID', sClass: 'whitespace-nowrap font-semibold', get: (v) => v.Id },
      {
        sKey: 'Title', sLabel: 'Title', sClass: 'min-w-48 break-words', get: (v) => v.Title,
        render: (v) => (
          <>
            {v.Title}
            {v.Rows > 0 && <small className="block text-muted">{t('trRows', { n: v.Rows })}</small>}
          </>
        ),
      },
      {
        sKey: 'DaysLeft', sLabel: 'Days Left', get: (v) => String(v.DaysLeft),
        render: (v) => (
          <span className={v.Purging || v.DaysLeft <= nSOON ? 'font-semibold text-danger' : ''}>
            <span className="text-muted md:hidden">Days Left: </span>
            {v.DaysLeft}
            {v.Purging && <small className="block">{t('trHalf')}</small>}
          </span>
        ),
      },
      number('Pictures', 'Pictures'),
      { sKey: 'DeletedBy', sLabel: 'Deleted By', get: (v) => v.DeletedBy },
      { sKey: 'DeletedAt', sLabel: 'Deleted At', sClass: 'whitespace-nowrap', get: (v) => formatDateTime(v.DeletedAt) },
    ],
    [bAll, t],
  )
  const vTable = useTable(aItems, aColumns, sName)
  const sView = JSON.stringify([vTable.sQuery, vTable.vFilters])
  const aKeys = vPicked.sView === sView ? vPicked.aKeys : []
  const vOn = new Set(aKeys)
  const aPicked = vTable.aFound.filter((v) => vOn.has(keyOf(v)))
  const aShown = vTable.aShown
  const bShown = aShown.length > 0 && aShown.every((v) => vOn.has(keyOf(v)))
  const pick = (a) => setPicked({ sView, aKeys: a })
  const toggle = (v) => pick(vOn.has(keyOf(v)) ? aKeys.filter((s) => s !== keyOf(v)) : [...aKeys, keyOf(v)])
  const toggleShown = () => {
    const aMine = aShown.map(keyOf)
    pick(bShown ? aKeys.filter((s) => !aMine.includes(s)) : [...new Set([...aKeys, ...aMine])])
  }

  const restore = (aWhich) =>
    run(async () => {
      setFailed([])
      const aProjects = aWhich.filter(isProject)
      const aBad = []
      let nDone = 0
      try {
        for (const v of aProjects) {
          await apiPost(`/projects/trash/${v.ProjectId}/restore`)
          nDone += 1
        }
        for (const { iProject, aKeys: a } of packs(aWhich.filter((v) => !isProject(v)))) {
          const v = await apiPost(`/projects/${iProject}/trash/restore`, { keys: a })
          nDone += v.Done
          aBad.push(...v.Failed)
        }
      } finally {
        pick([])
        setFailed(aBad)
        await onChanged()
      }
      if (nDone) toast(t('trRestored', { n: nDone }))
      if (aBad.length) toast(t('trNotRestored', { n: aBad.length }), 'warn')
    })

  const aRestorable = aPicked.filter((v) => !v.Purging)
  const aAll = [
    { sKey: 'Pick', sLabel: '', bPlain: true, get: () => '', render: (v) => <input type="checkbox" className="pick" aria-label={t('trPick', { id: v.Id })} checked={vOn.has(keyOf(v))} disabled={bBusy} onChange={() => toggle(v)} /> },
    ...aColumns,
    {
      sKey: 'Do', sLabel: '', bPlain: true, sClass: 'is-actions', get: () => '',
      render: (v) => (
        <span className="flex justify-end gap-2 max-md:justify-start">
          {!v.Purging && (
            <Button bSmall sKind="plain" disabled={bBusy} onClick={() => restore([v])}>
              {t('restore')}
            </Button>
          )}
          {canPurge && (
            <Button bSmall sKind="danger" disabled={bBusy} onClick={() => setPurge([v])}>
              {t('trashPurge')}
            </Button>
          )}
        </span>
      ),
    },
  ]
  const nSoon = aItems.filter((v) => v.DaysLeft <= nSOON).length

  return (
    <>
      {nSoon > 0 && <Notice sType="warn">{t('trSoon', { n: nSoon, d: nSOON })}</Notice>}
      <Notice>{sError}</Notice>
      {aFailed.length > 0 && (
        <Notice sType="warn">
          {t('trNotRestored', { n: aFailed.length })}{' '}
          {aFailed.slice(0, 5).map((v) => `${v.Id}: ${v.Message}`).join('. ')}
          {aFailed.length > 5 && ` ${t('bkMore', { n: aFailed.length - 5 })}`}
        </Notice>
      )}
      {aItems.length > 0 && (
        <div className={`pick-bar ${aPicked.length ? 'is-on' : ''}`}>
          <label className="check font-semibold">
            <input type="checkbox" checked={bShown} disabled={bBusy || !aShown.length} onChange={toggleShown} />
            {aPicked.length ? t('trPicked', { n: aPicked.length }) : t('trPickShown')}
          </label>
          {aPicked.length < vTable.nFound && vTable.nFound > aShown.length && (
            <button type="button" className="link" disabled={bBusy} onClick={() => pick(vTable.aFound.map(keyOf))}>
              {t('trPickAll', { n: vTable.nFound })}
            </button>
          )}
          {aPicked.length > 0 && (
            <button type="button" className="link" disabled={bBusy} onClick={() => pick([])}>
              {t('trPickNone')}
            </button>
          )}
          <span className="ml-auto flex flex-wrap gap-2">
            <Button bSmall sKind="plain" disabled={bBusy || !aRestorable.length} onClick={() => restore(aRestorable)}>
              {t('restore')}
            </Button>
            {canPurge && (
              <Button bSmall sKind="danger" disabled={bBusy || !aPicked.length} onClick={() => setPurge(aPicked)}>
                {t('trashPurge')}
              </Button>
            )}
          </span>
        </div>
      )}
      <DataTable vTable={vTable} aColumns={aAll} rowKey={keyOf} rowClass={(v) => (vOn.has(keyOf(v)) ? 'is-picked' : undefined)} sEmpty={t('trashEmpty')} />
      {aPurge && (
        <PurgeDialog
          aItems={aPurge}
          packs={packs}
          onClose={() => setPurge(null)}
          onDone={async (bChanged) => {
            if (bChanged) {
              pick([])
              await onChanged()
            }
          }}
        />
      )}
    </>
  )
}
