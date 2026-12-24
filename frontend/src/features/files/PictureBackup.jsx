// =========================
// CADANGAN GAMBAR: mengunduh gambar project sebagai ZIP, untuk disimpan sendiri (misalnya ditarik ke Google Drive).
// ZIP disusun di browser. Bila sangat besar, dipecah menjadi beberapa file.
// =========================
import { useEffect, useRef, useState } from 'react'
import { apiFetch, apiPost, saveBlob } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import Icon from '../../shared/Icon.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import PicturePurge from './PicturePurge.jsx'
import makeZip, { safeName } from './zip.js'

const nPART = 300 * 1024 * 1024
const nPARALLEL = 5

export default function PictureBackup({ vProject, aLogs }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bBusy, sError, run, runLoad } = useAction()
  const [vList, setList] = useState(null)
  const [bOpen, setOpen] = useState(false)
  const [bPurge, setPurge] = useState(false)
  const [sLog, setLog] = useState('')
  const [bAll, setAll] = useState(false)
  const [nDone, setDone] = useState(0)
  const vStop = useRef(false)
  const sPath = `/projects/${vProject.ProjectId}`

  useEffect(() => {
    runLoad(async () => setList(await apiFetch(`${sPath}/files-backup`)))
    return () => {
      vStop.current = true
    }
  }, [sPath, runLoad])

  if (!vList && sError) return <Notice>{sError}</Notice>
  if (!vList) return <p className="text-muted">{t('loading')}</p>
  if (!vList.Files.length) return <p className="card p-5 text-muted">{t('zipNone')}</p>
  const aNew = vList.Files.filter((v) => v.FileId > vList.LastId)
  const aPick = (bAll || !aNew.length ? vList.Files : aNew).filter((v) => !sLog || v.Log === sLog)
  const logName = (pCode) => aLogs.find((v) => v.Code === pCode)?.Name ?? pCode
  // Dihitung sebagai cadangan bila semua gambar yang belum dicadangkan ikut di ZIP ini
  const bCovers = aNew.every((v) => aPick.includes(v))
  const size = (a) => (a.reduce((n, v) => n + v.Size, 0) / 1048576).toFixed(1)

  function start() {
    setLog('')
    setAll(false)
    setDone(0)
    setOpen(true)
  }

  const download = () =>
    run(async () => {
      vStop.current = false
      setDone(0)
      const sDay = new Date().toLocaleDateString('sv').replaceAll('-', '')
      const sRoot = safeName(vProject.Name)
      let vZip = makeZip()
      let nPart = 0
      let nMissing = 0
      // Gambar yang baru saja dihapus orang lain dilewati. Gangguan lain menghentikan semuanya, dan tidak dicatat sebagai cadangan.
      const read = (v) =>
        apiFetch(`${sPath}/records/${v.Log}/files/${v.FileId}`, { bFile: true }).catch((e) => {
          if (e.nHttp !== 404) throw e
          nMissing += 1
        })
      const save = (pLast) => {
        nPart += 1
        const sPart = pLast && nPart === 1 ? '' : ` ${t('zipPart', { n: nPart })}`
        saveBlob(vZip.finish(), `${sLog ? safeName(logName(sLog)) : 'All Logs'} ${t('zipPictures')}-${sRoot}-${sDay}${sPart}.zip`)
        vZip = makeZip()
      }
      for (let i = 0; i < aPick.length; i += nPARALLEL) {
        const aGroup = aPick.slice(i, i + nPARALLEL)
        const aBlobs = await Promise.all(aGroup.map(read))
        if (vStop.current) return
        for (const [n, v] of aGroup.entries()) {
          if (!aBlobs[n]) continue
          const { vBlob } = aBlobs[n]
          const sType = { 'image/png': 'png', 'image/jpeg': 'jpg' }[vBlob.type] ?? 'webp'
          vZip.add(`${sRoot}/${safeName(logName(v.Log))}/${safeName(v.Name)}.${sType}`, new Uint8Array(await vBlob.arrayBuffer()), new Date(v.CreatedAt))
        }
        setDone(i + aGroup.length)
        if (vZip.nSize > nPART && i + nPARALLEL < aPick.length) save(false)
      }
      save(true)
      if (bCovers) setList(await apiPost(`${sPath}/files-backup`, { lastId: Math.max(...aPick.map((v) => v.FileId)) }))
      setOpen(false)
      toast(t(nMissing ? 'zipMissing' : 'zipDone', { n: aPick.length - nMissing, x: nMissing }), nMissing ? 'warn' : 'ok')
    })

  return (
    <section className="card backup">
      <Icon sName="image" />
      <div>
        <b>{t('zipTitle')}</b>
        <p className={aNew.length ? 'text-danger' : 'text-muted'}>
          {vList.LastAt ? t('zipLast', { date: formatDateTime(vList.LastAt) }) : t('zipNever')} {t(aNew.length ? 'zipNew' : 'zipUpToDate', { n: aNew.length })}
        </p>
      </div>
      <Button sKind="plain" onClick={start}>
        <Icon sName="download" />
        {t('zipButton')}
      </Button>
      <Button sKind="danger" onClick={() => setPurge(true)}>
        {t('purgeButton')}
      </Button>
      {bPurge && <PicturePurge vProject={vProject} vList={vList} logName={logName} onList={setList} onClose={() => setPurge(false)} />}
      {bOpen && (
        <Modal
          sTitle={t('zipTitle')}
          onClose={() => {
            vStop.current = true
            setOpen(false)
          }}
          vFoot={
            <Button disabled={bBusy || !aPick.length} onClick={download}>
              {bBusy ? `${nDone} / ${aPick.length}` : t('zipGet', { n: aPick.length, mb: size(aPick) })}
            </Button>
          }
        >
          <p>{t('zipHint')}</p>
          {aNew.length > 0 && aNew.length < vList.Files.length && (
            <div className="grid gap-2">
              {[false, true].map((b) => (
                <label key={String(b)} className="flex items-center gap-2.5">
                  <input type="radio" name="zip" checked={bAll === b} disabled={bBusy} onChange={() => setAll(b)} />
                  {t(b ? 'zipAll' : 'zipOnlyNew', { n: b ? vList.Files.length : aNew.length })}
                </label>
              ))}
            </div>
          )}
          <Select sLabel={t('zipLog')} sHint={!bCovers && t('zipPartial', { n: aNew.filter((v) => !aPick.includes(v)).length })} value={sLog} disabled={bBusy} onChange={(e) => setLog(e.target.value)}>
            <option value="">{t('zipEvery')}</option>
            {[...new Set(vList.Files.map((v) => v.Log))].map((s) => (
              <option key={s} value={s}>
                {logName(s)}
              </option>
            ))}
          </Select>
          <Notice>{sError}</Notice>
        </Modal>
      )}
    </section>
  )
}
