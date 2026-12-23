// =========================
// SALIN SKENARIO DARI TAHAP SEBELUMNYA (UT -> SIT, SIT -> UAT). Hanya menampilkan skenario yang belum pernah disalin dan tidak CLOSED.
// =========================
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { vTEST_STATUS } from './testFields.js'
import Value from './Value.jsx'

export default function CopyDialog({ iProject, aLogs, aHave, onCopy, onClose }) {
  const { t } = usePrefs()
  const [sFrom, setFrom] = useState(aLogs[0].Code)
  const [aSource, setSource] = useState(null)
  const [aIds, setIds] = useState([])
  const { sError: sLoadError, runLoad } = useAction()
  const { bBusy, sError, run } = useAction()

  useEffect(() => {
    runLoad(async () => {
      const aAll = []
      for (let iAfter = 0; iAfter !== null; ) {
        const vData = await apiFetch(`/projects/${iProject}/records/${sFrom}?after=${iAfter}`)
        aAll.push(...vData.Rows)
        iAfter = vData.Next
      }
      setSource(aAll)
    })
  }, [iProject, sFrom, runLoad])

  const vCopied = new Set(aHave.map((v) => v.SourceId))
  const aLeft = aSource?.filter((v) => v.Status !== 'CLOSED' && !vCopied.has(v.Id)) ?? []
  const bAll = aLeft.length > 0 && aIds.length === aLeft.length
  const toggle = (i) => setIds((a) => (a.includes(i) ? a.filter((x) => x !== i) : [...a, i]))

  return (
    <Modal
      bWide
      sTitle={aLogs.length > 1 ? t('copyFrom') : t('copyFromLog', { name: aLogs[0].Name })}
      onClose={onClose}
      onSubmit={() => run(async () => { await onCopy(sFrom, aIds); onClose() })}
      vFoot={
        <>
          <Button sKind="plain" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" bBusy={bBusy} disabled={!aIds.length}>
            {t('copyCount', { n: aIds.length })}
          </Button>
        </>
      }
    >
      <p className="text-muted">{t('copyHint')}</p>
      {aLogs.length > 1 && (
        <Select
          sLabel={t('copySource')}
          value={sFrom}
          onChange={(e) => {
            setFrom(e.target.value)
            setSource(null)
            setIds([])
          }}
        >
          {aLogs.map((v) => (
            <option key={v.Code} value={v.Code}>
              {v.Name}
            </option>
          ))}
        </Select>
      )}
      <Notice>{sLoadError || sError}</Notice>
      {!aSource && !sLoadError && <p>{t('loading')}</p>}
      {aSource && !aLeft.length && <p>{t('copyNone')}</p>}
      {aLeft.length > 0 && (
        <div>
          <label className="check border-b border-line font-semibold">
            <input type="checkbox" checked={bAll} onChange={() => setIds(bAll ? [] : aLeft.map((v) => v.RowId))} />
            {t('selectAll', { n: aLeft.length })}
          </label>
          {aLeft.map((v) => (
            <label key={v.RowId} className="check">
              <input type="checkbox" checked={aIds.includes(v.RowId)} onChange={() => toggle(v.RowId)} />
              <span className="min-w-0 flex-1">
                <b>{v.Id}</b> {v.Title}
                <br />
                <span className="text-muted">{[v.Application, v.Section, v.Module, v.Tab].filter(Boolean).join(' › ')}</span>
              </span>
              <Value vField={{ vColors: vTEST_STATUS }} sValue={v.Status} />
            </label>
          ))}
        </div>
      )}
    </Modal>
  )
}
