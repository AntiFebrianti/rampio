// Menu Excel di halaman log: export semua, export hasil filter, import, template kosong, dan sync otomatis
import { useState } from 'react'
import { apiDownload } from '../../shared/api.service.js'
import Menu from '../../shared/Menu.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import FeedDialog from './FeedDialog.jsx'
import ImportDialog from './ImportDialog.jsx'

export default function ExcelMenu({ iProject, vLog, vKind, aRows, vTable, bEdit, bManage, getOptions, onImported }) {
  const { t } = usePrefs()
  const toast = useToast()
  const [bBusy, setBusy] = useState(false)
  const [bImport, setImport] = useState(false)
  const [bFeed, setFeed] = useState(false)
  const sPath = `/projects/${iProject}/records/${vLog.Code}`
  const bFiltered = vTable.nFound !== aRows.length

  async function download(pPath, pBody) {
    setBusy(true)
    try {
      await apiDownload(pPath, pBody)
      toast(t('downloaded'))
    } catch (vErr) {
      toast(vErr.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const aItems = [
    aRows.length > 0 && { sIcon: 'download', sText: t('exportAll', { n: aRows.length }), onClick: () => download(`${sPath}/export`, {}) },
    bFiltered && vTable.nFound > 0 && { sIcon: 'filter', sText: t('exportShown', { n: vTable.nFound }), onClick: () => download(`${sPath}/export`, { rowIds: vTable.aFound.map((v) => v.RowId) }) },
    bEdit && { sIcon: 'upload', sText: t('import'), onClick: () => setImport(true) },
    { sIcon: 'sheet', sText: t('template'), onClick: () => download(`${sPath}/template`) },
    bManage && { sIcon: 'clock', sText: t('feedMenu'), onClick: () => setFeed(true) },
  ].filter(Boolean)

  return (
    <>
      <Menu sIcon="sheet" sLabel="Excel" aItems={aItems} bBusy={bBusy} />
      {bImport && <ImportDialog sPath={sPath} vLog={vLog} vKind={vKind} bEmpty={aRows.length === 0} getOptions={getOptions} onTemplate={() => download(`${sPath}/template`)} onImported={onImported} onClose={() => setImport(false)} />}
      {bFeed && <FeedDialog sPath={sPath} sLogName={vLog.Name} onClose={() => setFeed(false)} />}
    </>
  )
}
