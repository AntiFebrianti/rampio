// =========================
// IMPORT EXCEL: 1) pilih file  2) pasangkan kolom  3) periksa hasilnya, baru simpan
// Tidak ada yang tersimpan sebelum tombol Simpan ditekan di langkah 3.
// =========================
import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { apiPost, apiPut, apiUpload } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { allFields } from '../records/kinds.js'
import { guessType, nMAX_CUSTOM, planFields } from './adjust.js'
import ImportCheck from './ImportCheck.jsx'
import ImportMap from './ImportMap.jsx'
import { unusedColumns } from './sheet.js'
import { slimXlsx } from './slim.js'

const nBATCH = 100 // disimpan bertahap, supaya file besar tidak melewati batas waktu server

export default function ImportDialog({ sPath, vLog, vKind, bEmpty, getOptions, onTemplate, onImported, onClose }) {
  const { t } = usePrefs()
  const { vProject, setLogs } = useOutletContext()
  const toast = useToast()
  const { bBusy, sError, setError, run } = useAction()
  const [sStep, setStep] = useState('FILE') // FILE | MAP | CHECK | DONE
  const [vFile, setFile] = useState(null) // { vBody, nPictures, sName }
  const [aSheets, setSheets] = useState([])
  const [sSheet, setSheet] = useState('')
  const [vMap, setMap] = useState({}) // { field: nomor kolom }
  const [vDefaults, setDefaults] = useState({})
  const [vPairs, setPairs] = useState({}) // { field: { nilai di Excel: nilai website } }
  const [vCheck, setCheck] = useState(null)
  const [aForce, setForce] = useState([]) // nomor baris dobel / bentrok yang dicentang
  const [nDone, setDone] = useState(0)
  const [vResult, setResult] = useState(null)
  const vSheet = aSheets.find((v) => v.Name === sSheet)
  // Hanya Admin & Manage yang boleh mengubah field. Ganti nama & sembunyikan hanya ditawarkan selama log masih kosong (migrasi).
  const bManage = vProject.Access === 'MANAGE'
  const bAdjust = bManage && bEmpty
  const [vAdjust, setAdjust] = useState({ bRename: true, bHide: true })
  const [aNewCols, setNewCols] = useState([]) // kolom Excel yang akan menjadi field baru
  const aFields = bAdjust ? allFields(vLog) : vKind.aFields
  const headerOf = (i) => vSheet.Headers[i] || t('columnNo', { n: i + 1 })

  // ID dari sistem lain tidak bisa dipakai sebagai ID website (sering berulang), jadi kolomnya diperlakukan sebagai kolom biasa
  const reOwn = new RegExp(`^${vProject.Code}-${vLog.Code}-\\d+$`, 'i')
  const isOwnId = (pSheet) => pSheet.Rows.some((v) => reOwn.test(v.Cells[pSheet.Map.Id] ?? ''))

  function use(pSheet) {
    setSheet(pSheet.Name)
    // Field tersembunyi hanya ikut dipasangkan saat log menyesuaikan diri dengan Excel
    const vUse = Object.fromEntries(Object.entries(pSheet.Map).filter(([s]) => (s === 'Id' ? isOwnId(pSheet) : true) && (s === 'Stamp' || aFields.some((f) => f.sKey === s))))
    setMap(vUse)
    setPairs({})
    // Migrasi: semua kolom berisi yang tidak punya padanan diusulkan menjadi field baru
    setNewCols(bAdjust ? unusedColumns(pSheet, vUse).slice(0, nMAX_CUSTOM - vLog.Custom.length) : [])
  }

  const choose = (pInput) =>
    pInput &&
    run(async () => {
      const vNew = { ...(await slimXlsx(pInput)), sName: pInput.name }
      const vData = await apiUpload(`${sPath}/import/read`, vNew.vBody)
      setFile(vNew)
      setSheets(vData.Sheets)
      // Lembar dengan kolom yang paling banyak dikenali dipilih lebih dulu
      use([...vData.Sheets].sort((x, y) => Object.keys(y.Map).length - Object.keys(x.Map).length)[0])
      setStep('MAP')
    })

  const changeHeader = (pNo) =>
    run(async () => {
      const vData = await apiUpload(`${sPath}/import/read?sheet=${encodeURIComponent(sSheet)}&header=${pNo}`, vFile.vBody)
      setSheets(vData.Sheets)
      use(vData.Sheets.find((v) => v.Name === sSheet))
    })

  const bodyOf = (pPairs, pMap = vMap, pDefaults = vDefaults) => ({
    rows: vSheet.Rows.map((v) => ({ No: v.No, Cells: Object.fromEntries(Object.entries(pMap).flatMap(([s, i]) => (v.Cells[i] ? [[s, v.Cells[i]]] : []))) })).filter((v) => Object.keys(v.Cells).length),
    defaults: Object.fromEntries(Object.entries(pDefaults).filter(([, s]) => s?.trim())),
    pairs: pPairs,
  })

  const check = (pPairs = vPairs, pDefaults = vDefaults) =>
    run(async () => {
      setCheck(await apiPost(`${sPath}/import/check`, bodyOf(pPairs, vMap, pDefaults)))
      setDefaults(pDefaults)
      setPairs(pPairs)
      setForce([])
      setStep('CHECK')
    })

  const aNew = vCheck?.Rows.filter((v) => v.State === 'NEW' || v.State === 'UPDATE' || aForce.includes(v.No)) ?? []

  // Field log disesuaikan tepat sebelum data pertama disimpan, jadi membatalkan import tidak meninggalkan perubahan apa pun
  async function adjustLog() {
    const bChange = aNewCols.length > 0 || (bAdjust && (vAdjust.bRename || vAdjust.bHide))
    if (!bChange) return vMap
    const aNew = aNewCols.map((i) => ({ sName: headerOf(i), sType: guessType(vSheet.Rows.map((v) => v.Cells[i])) }))
    const { body, aNames } = planFields({ vLog, aFields: allFields(vLog), vMap, headerOf, aNew, bRename: bAdjust && vAdjust.bRename, bHide: bAdjust && vAdjust.bHide })
    const aLogs = await apiPut(`/projects/${vProject.ProjectId}/logs/${vLog.Code}/fields`, body)
    const aCustom = aLogs.find((v) => v.Code === vLog.Code).Custom
    const vNew = { ...vMap, ...Object.fromEntries(aNames.map((s, n) => [aCustom.find((v) => v.Label === s).Key, aNewCols[n]])) }
    setLogs(aLogs)
    setMap(vNew)
    setNewCols([])
    return vNew
  }

  const save = () =>
    run(async () => {
      const vBody = bodyOf(vPairs, await adjustLog())
      const vChosen = new Set(aNew.map((v) => v.No))
      const aSend = vBody.rows.filter((v) => vChosen.has(v.No))
      // Baris NEW ikut "force": user sudah melihatnya sebagai data baru, walaupun judulnya sama dengan baris di kelompok sebelumnya
      const aSure = [...aForce, ...aNew.filter((v) => v.State === 'NEW').map((v) => v.No)]
      const vSum = { New: 0, Updated: 0, Skipped: [] }
      try {
        for (let i = 0; i < aSend.length; i += nBATCH) {
          const vPart = await apiPost(`${sPath}/import/save`, { ...vBody, rows: aSend.slice(i, i + nBATCH), force: aSure })
          vSum.New += vPart.New
          vSum.Updated += vPart.Updated
          vSum.Skipped.push(...vPart.Skipped)
          setDone(i + nBATCH)
        }
      } catch (vErr) {
        // Sebagian mungkin sudah tersimpan. Diperiksa ulang dari server, supaya simpan berikutnya tidak membuat data dobel.
        onImported()
        setDone(0)
        setForce([])
        setCheck(null)
        setStep('MAP')
        throw new Error(t('importStopped', { n: vSum.New + vSum.Updated, error: vErr.message }), { cause: vErr })
      }
      onImported()
      if (vSum.Skipped.length) {
        setResult(vSum)
        return setStep('DONE')
      }
      toast(t('importDone', { a: vSum.New, b: vSum.Updated }))
      onClose()
    })

  const vFoot = {
    FILE: (
      <Button sKind="plain" onClick={onClose}>
        {t('cancel')}
      </Button>
    ),
    MAP: (
      <>
        <Button sKind="plain" disabled={bBusy} onClick={() => { setError(''); setStep('FILE') }}>
          {t('back')}
        </Button>
        <Button bBusy={bBusy} disabled={!Object.keys(vMap).length} onClick={() => check()}>
          {t('importCheck')}
        </Button>
      </>
    ),
    CHECK: (
      <>
        {bBusy && nDone > 0 && <span className="mr-auto self-center text-muted">{t('importProgress', { a: Math.min(nDone, aNew.length), b: aNew.length })}</span>}
        <Button sKind="plain" disabled={bBusy} onClick={() => { setError(''); setStep('MAP') }}>
          {t('back')}
        </Button>
        <Button bBusy={bBusy} disabled={!aNew.length} onClick={save}>
          {t('importSave', { n: aNew.length })}
        </Button>
      </>
    ),
    DONE: <Button onClick={onClose}>{t('close')}</Button>,
  }[sStep]

  return (
    <Modal bWide sTitle={t('importTo', { name: vLog.Name })} onClose={() => !bBusy && onClose()} vFoot={vFoot}>
      <Notice>{sError}</Notice>
      {sStep === 'FILE' && (
        <>
          <label className={`drop ${bBusy ? 'opacity-50' : ''}`} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); choose(e.dataTransfer.files[0]) }}>
            <b>{bBusy ? t('importReading') : t('importChoose')}</b>
            <span className="text-muted">{t('importChooseHint')}</span>
            <input type="file" accept=".xlsx" className="sr-only" disabled={bBusy} onChange={(e) => { choose(e.target.files[0]); e.target.value = '' }} />
          </label>
          <p className="text-muted">
            {t('importTip')}{' '}
            <button type="button" className="link" onClick={onTemplate}>
              {t('template')}
            </button>
          </p>
        </>
      )}
      {sStep === 'MAP' && (
        <ImportMap
          vFile={vFile}
          aSheets={aSheets}
          vSheet={vSheet}
          aFields={aFields}
          vMap={vMap}
          setMap={(v) => {
            setMap(v)
            setNewCols((a) => a.filter((i) => !Object.values(v).includes(i)))
          }}
          bTest={vLog.IsTest}
          bManage={bManage}
          bAdjust={bAdjust}
          vAdjust={vAdjust}
          setAdjust={setAdjust}
          aNewCols={aNewCols}
          setNewCols={setNewCols}
          nLeft={nMAX_CUSTOM - vLog.Custom.length - aNewCols.length}
          vDefaults={vDefaults}
          setDefaults={setDefaults}
          getOptions={getOptions}
          bBusy={bBusy}
          onSheet={(s) => use(aSheets.find((v) => v.Name === s))}
          onHeader={changeHeader}
        />
      )}
      {sStep === 'CHECK' && <ImportCheck vCheck={vCheck} vPairs={vPairs} aForce={aForce} setForce={setForce} bBusy={bBusy} bOwn={'Stamp' in vMap} aFields={aFields} vDefaults={vDefaults} getOptions={getOptions} onApply={check} />}
      {sStep === 'DONE' && (
        <>
          <Notice sType="info">{t('importDone', { a: vResult.New, b: vResult.Updated })}</Notice>
          <b>{t('importSkipped', { n: vResult.Skipped.length })}</b>
          <ul className="import-rows">
            {vResult.Skipped.map((v) => (
              <li key={v.No}>
                <span className="text-muted">{t('rowNo', { n: v.No })}</span>
                <span>
                  <b>{v.Title}</b>
                  <span className="block text-muted">{v.Errors.join('. ')}</span>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </Modal>
  )
}
