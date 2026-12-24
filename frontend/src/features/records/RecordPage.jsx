// =========================
// HALAMAN SEBUAH LOG: SIT, UAT, List Issue, Training, dan lainnya. Bentuknya disusun kinds.js dari pengaturan log.
// ?open=MYF-ISS-0001 di alamat membuka datanya langsung
// =========================
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useOutletContext, useParams, useSearchParams } from 'react-router-dom'
import { apiUpload } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { readLocal, writeLocal } from '../../shared/storage.js'
import FilterChips from '../../shared/table/FilterChips.jsx'
import FilterPopup from '../../shared/table/FilterPopup.jsx'
import Pager from '../../shared/table/Pager.jsx'
import useTable from '../../shared/table/useTable.js'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useMobile from '../../shared/useMobile.js'
import ExcelMenu from '../excel/ExcelMenu.jsx'
import Gallery from '../files/Gallery.jsx'
import { uploadPath } from '../files/shrink.js'
import { guestCan, guestField } from '../guest/rules.js'
import LogSettings from '../logs/LogSettings.jsx'
import { aLEVEL_NAMES, childNames, listValues } from '../master/tree.js'
import CopyDialog from './CopyDialog.jsx'
import GuideDialog from './GuideDialog.jsx'
import { buildKind, canEdit, columnsFor, isNeeded, missingFields, summarize } from './kinds.js'
import RecordCards from './RecordCards.jsx'
import RecordForm from './RecordForm.jsx'
import RecordTable from './RecordTable.jsx'
import useRecords from './useRecords.js'
import Value from './Value.jsx'

const aNONE = []

// Log dicari dari alamat, lalu halamannya dibuat ulang setiap pindah log
export default function RecordPage() {
  const { t } = usePrefs()
  const { sLog } = useParams()
  const { aLogs } = useOutletContext()
  const vLog = aLogs?.find((v) => v.Code === sLog)
  if (vLog) return <LogPage key={vLog.Code} vLog={vLog} />
  return (
    <main className="page">
      <p className="text-muted">{t(aLogs ? 'logMissing' : 'loading')}</p>
    </main>
  )
}

function LogPage({ vLog }) {
  const { t } = usePrefs()
  const { vUser } = useAuth()
  const { vProject, vMaster, loadMaster, aLogs, loadLogs } = useOutletContext()
  const toast = useToast()
  const bMobile = useMobile()
  const [bPhoneTable, setPhoneTable] = useState(readLocal('DFM_VIEW') === 'TABLE') // pilihan tampilan di HP
  const bCards = bMobile && !bPhoneTable
  const vData = useRecords(vProject.ProjectId, vLog.Code)
  const aRows = vData.aRows ?? aNONE
  const vKind = useMemo(() => buildKind(vLog), [vLog])
  // Source ID disembunyikan selama project belum punya data di tahap sebelumnya
  const bHasSource = aLogs.some((v) => vLog.Sources.includes(v.Type) && v.Total > 0) || aRows.some((v) => v.SourceId)
  const aFields = useMemo(() => vKind.aFields.filter((f) => f.sKey !== 'SourceId' || bHasSource), [vKind, bHasSource])
  const aColumns = useMemo(() => columnsFor(aFields, aRows), [aFields, aRows])
  const [vParams, setParams] = useSearchParams()
  const sOpenId = vParams.get('open')
  const vTable = useTable(aRows, aFields)
  const [bAll, setAll] = useState(false)
  const [vFilter, setFilter] = useState(null) // { sKey, vRect }
  const [vDialog, setDialog] = useState(null) // { sType: FORM | COPY | GUIDE | FIELDS | PICTURES, vRow, vPreset }
  const bEdit = vProject.Access !== 'VIEW'
  const bGuest = Boolean(vUser.Guest) // client yang masuk lewat link
  const canWrite = (f, pRow) => bEdit && canEdit(f, pRow) && (!bGuest || guestCan(vKind, f, pRow, vUser))
  const fieldFor = (f, pRow) => (bGuest ? guestField(vKind, f, pRow) : f)
  const vSum = useMemo(() => summarize(vLog, aRows), [vLog, aRows])
  const closePictures = useCallback(() => setDialog(null), [])
  const closeFilter = useCallback(() => setFilter(null), [])

  function pickView(pTable) {
    setPhoneTable(pTable)
    writeLocal('DFM_VIEW', pTable ? 'TABLE' : 'CARDS')
  }

  // UAT ditawarkan sebagai Source hanya bila project ini punya isi di UAT Internal
  const bHasUat = aLogs.some((v) => v.Type === 'UAT_INT' && v.Total > 0)
  const aCopyFrom = bGuest ? aNONE : aLogs.filter((v) => vLog.CopyFrom.includes(v.Type) && v.Total > 0) // hanya tahap sebelumnya: UT -> SIT -> UAT
  const getOptions = (f, pRow) =>
    f.sList ? listValues(vMaster, f.sList).filter((s) => f.sList !== 'SOURCE' || s !== 'UAT' || bHasUat) : childNames(vMaster, aLEVEL_NAMES.indexOf(f.sKey), pRow)

  // Jumlah data log lain (dipakai Source, Salin, dan Overview) disegarkan saat halaman dibuka
  useEffect(() => {
    loadLogs().catch(() => {})
  }, [loadLogs])

  // Memberi tahu nilai baru yang masuk Master, terutama bila mirip dengan yang sudah ada
  function saved(pData) {
    const vNear = pData.Added.find((v) => v.Near)
    if (pData.Added.length) loadMaster()
    if (vNear) toast(t('savedNear', { value: vNear.Value, near: vNear.Near }))
    else if (pData.Added.length) toast(t('savedNew', { values: pData.Added.map((v) => v.Value).join(', ') }))
    else toast(t('savedId', { id: pData.Row.Id }))
  }

  async function saveCell(pRow, pChanges) {
    // Status baru yang mewajibkan field lain (misalnya FAILED butuh Actual Result): lanjutkan di form
    const vNew = { ...pRow, ...pChanges }
    if (missingFields(aFields, vNew).some((f) => !isNeeded(f, pRow))) {
      open(pRow, vNew.Status === 'FAILED' && vKind.bTest && !vNew.RetestStatus ? { ...pChanges, RetestStatus: 'IN PROGRESS' } : pChanges)
      return ''
    }
    try {
      saved(await vData.update(pRow, pChanges))
      return ''
    } catch (vErr) {
      return vErr.message // ditampilkan di selnya, teks yang diketik tetap ada
    }
  }

  const { setCell } = vData
  const open = useCallback(
    (pRow, pPreset) => {
      setDialog({ sType: 'FORM', vRow: pRow, vPreset: pPreset })
      if (pRow && bEdit) setCell(pRow.RowId, '')
    },
    [bEdit, setCell],
  )

  useEffect(() => {
    if (!sOpenId || !vData.aRows) return
    const vFound = vData.aRows.find((v) => v.Id === sOpenId)
    if (vFound) open(vFound)
    else toast(t('idMissing', { id: sOpenId }))
    setParams({}, { replace: true })
  }, [sOpenId, vData.aRows, open, setParams, toast, t])

  async function saveForm(pBase, pValues, pPictures) {
    if (vOpen) return saved(await vData.update(pBase, pValues))
    const vNew = await vData.create(pValues)
    let nSent = 0
    try {
      for (const v of pPictures) {
        await apiUpload(uploadPath(`/projects/${vProject.ProjectId}/records/${vLog.Code}`, vNew.Row.RowId, v), v.vBody)
        nSent += 1
      }
    } catch (vErr) {
      vData.setFiles(vNew.Row.RowId, nSent)
      return toast(t('picFailed', { id: vNew.Row.Id, n: pPictures.length - nSent, error: vErr.message })) // datanya sendiri sudah tersimpan
    }
    if (nSent) vData.setFiles(vNew.Row.RowId, nSent)
    saved(vNew)
  }

  function closeForm() {
    if (vDialog?.vRow && bEdit) vData.setCell(null)
    setDialog(null)
  }

  const vOpen = vDialog?.sType === 'FORM' ? vDialog.vRow : null
  const vOther = vOpen && vData.aEditing.find((v) => v.RowId === vOpen.RowId)

  return (
    <main className="page is-full">
      <div className="page-head">
        <h1 className="page-title">{vLog.Name}</h1>
        <div className="stats">
          <span>
            <b>{aRows.length}</b> Total
          </span>
          {Object.entries(vSum.vCount).map(([s, n]) => (
            <span key={s}>
              <b>{n}</b> <Value vField={{ vColors: vSum.vColors }} sValue={s} />
            </span>
          ))}
          <span title={vSum.sHow}>
            <b>{vSum.sValue}</b> {vSum.sName}
          </span>
        </div>
        <div className="page-actions">
          <Button sKind="plain" onClick={() => setDialog({ sType: 'GUIDE' })}>
            <Icon sName="book" />
            {t('guide')}
          </Button>
          {vProject.Access === 'MANAGE' && (
            <Button sKind="plain" onClick={() => setDialog({ sType: 'FIELDS' })}>
              <Icon sName="gear" />
              {t('logSettings')}
            </Button>
          )}
          {vData.aRows && !bGuest && (
            <ExcelMenu
              iProject={vProject.ProjectId}
              vLog={vLog}
              vKind={{ ...vKind, aFields }}
              aRows={aRows}
              vTable={vTable}
              bEdit={bEdit}
              bManage={vProject.Access === 'MANAGE'}
              getOptions={getOptions}
              onImported={() => {
                vData.load()
                Promise.all([loadMaster(), loadLogs()]).catch(() => {})
              }}
            />
          )}
          {bEdit && aCopyFrom.length > 0 && (
            <Button sKind="plain" disabled={!vData.aRows} onClick={() => setDialog({ sType: 'COPY' })}>
              <Icon sName="copy" />
              {aCopyFrom.length > 1 ? t('copyFrom') : t('copyFromLog', { name: aCopyFrom[0].Name })}
            </Button>
          )}
          {bEdit && !(bGuest && vKind.bTest) && (
            <Button disabled={!vData.aRows} onClick={() => open(null)}>
              <Icon sName="plus" />
              {t(bGuest ? 'guestAdd' : 'add')}
            </Button>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <input type="search" className="field-input md:w-72" placeholder={t('searchAll')} aria-label={t('searchAll')} value={vTable.sQuery} onChange={(e) => vTable.setQuery(e.target.value)} />
        {bMobile && (
          <div className="segmented" role="group" aria-label={t('viewAs')}>
            {[false, true].map((b) => (
              <button key={String(b)} type="button" aria-pressed={bPhoneTable === b} onClick={() => pickView(b)}>
                {t(b ? 'viewTable' : 'viewCards')}
              </button>
            ))}
          </div>
        )}
        {bMobile && (
          <Button sKind="plain" onClick={() => setFilter({ sKey: 'Status', vRect: null })}>
            <Icon sName="filter" />
            {t('filterSort')}
          </Button>
        )}
        {!bCards && (
          <Button sKind="plain" onClick={() => setAll((b) => !b)}>
            {t(bAll ? 'mainColumns' : 'allColumns')}
          </Button>
        )}
        <span className="text-muted">{t(!bEdit ? 'viewOnly' : bGuest ? 'guestHint' : bCards ? 'hintTap' : bMobile ? 'hintRow' : 'hintCell')}</span>
      </div>
      <FilterChips aColumns={aFields} vTable={vTable} />

      {vData.sError && (
        <div className="flex flex-wrap items-center gap-3">
          <Notice>{vData.sError}</Notice>
          <Button sKind="plain" onClick={vData.load}>
            {t('retry')}
          </Button>
        </div>
      )}
      {!vData.aRows && !vData.sError && <p className="text-muted">{t('loading')}</p>}
      {vData.aRows && !vTable.nFound && (
        <div className="card empty">
          <b>{t(aRows.length ? 'noMatch' : `${vKind.sPrefix}None`)}</b>
          <span className="text-muted">{t(aRows.length ? 'noMatchHint' : bEdit ? `${vKind.sPrefix}NoneHint` : 'viewOnly')}</span>
        </div>
      )}
      {vTable.nFound > 0 && (
        <>
          {bCards ? (
            <RecordCards vKind={vKind} vTable={vTable} aEditing={vData.aEditing} onOpen={(v) => open(v)} />
          ) : (
            <RecordTable
              aFields={bAll ? aColumns : aColumns.filter((f) => f.bMain)}
              vTable={vTable}
              bTap={bMobile}
              canWrite={canWrite}
              fieldFor={fieldFor}
              aEditing={vData.aEditing}
              getOptions={getOptions}
              onFilter={(sKey, vRect) => setFilter({ sKey, vRect: bMobile ? null : vRect })}
              onOpen={(v) => open(v)}
              onPictures={(v) => setDialog({ sType: 'PICTURES', vRow: v })}
              onCell={vData.setCell}
              onSave={saveCell}
            />
          )}
          <Pager vTable={vTable} />
        </>
      )}

      {vFilter && (
        <FilterPopup
          key={vFilter.sKey}
          {...vFilter}
          aColumns={aColumns}
          vTable={vTable}
          onColumn={(sKey) => setFilter({ sKey, vRect: null })}
          onClose={closeFilter}
          renderValue={(sKey, s) => <Value vField={{ vColors: aFields.find((f) => f.sKey === sKey)?.vColors }} sValue={s} />}
        />
      )}
      {vDialog?.sType === 'FORM' && (
        <RecordForm
          key={vOpen?.RowId ?? 'new'}
          vRow={vOpen}
          vProject={vProject}
          vKind={{ ...vKind, aFields }}
          vPreset={vDialog.vPreset}
          bEdit={bEdit}
          bDelete={vProject.Access === 'MANAGE' || (bEdit && !bGuest && vOpen?.CreatedById === vUser.UserId)}
          sBusyWith={vOther?.User}
          getOptions={getOptions}
          onCount={vData.setFiles}
          onSave={saveForm}
          onDelete={async (pRow) => {
            await vData.remove(pRow)
            toast(t('deleted', { id: pRow.Id }))
          }}
          onClose={closeForm}
        />
      )}
      {vDialog?.sType === 'PICTURES' && <Gallery sPath={`/projects/${vProject.ProjectId}/records/${vLog.Code}`} vRow={vDialog.vRow} onClose={closePictures} />}
      {vDialog?.sType === 'COPY' && (
        <CopyDialog iProject={vProject.ProjectId} aLogs={aCopyFrom} aHave={aRows} onCopy={async (sFrom, a) => toast(t('copied', { n: await vData.copy(sFrom, a) }))} onClose={closeForm} />
      )}
      {vDialog?.sType === 'GUIDE' && <GuideDialog bTest={vKind.bTest} aFields={aFields} onClose={closeForm} />}
      {vDialog?.sType === 'FIELDS' && <LogSettings vLog={vLog} onClose={closeForm} />}
    </main>
  )
}
