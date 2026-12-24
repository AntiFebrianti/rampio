// =========================
// RIWAYAT EDIT, nStart baris dulu. Diambil per halaman dari server.
// sItem = ID skenario (kosong = seluruh project).
// =========================
import { useEffect, useState } from 'react'
import { apiFetch } from './api.service.js'
import { formatDateTime } from './format.js'
import { usePrefs } from './PrefsContext.jsx'
import Pager from './table/Pager.jsx'
import { Notice } from './ui.jsx'
import useAction from './useAction.js'

const aSIZES = [3, 10, 25, 50]
const nMAX = 500 // batas server untuk satu pengambilan

export default function EditHistory({ iProject, sItem = '', nStart = 3 }) {
  const { t } = usePrefs()
  const { sError, runLoad } = useAction()
  const [vData, setData] = useState(null)
  const [iPage, setPage] = useState(0)
  const [nSize, setSize] = useState(nStart)
  const [nMore, setMore] = useState(0)
  const iFrom = iPage * nSize
  const nLimit = Math.min(nMAX, nSize + nMore)

  useEffect(() => {
    let bOld = false // balasan halaman sebelumnya yang datang terlambat diabaikan
    runLoad(async () => {
      const vNew = await apiFetch(`/projects/${iProject}/edits?item=${sItem}&offset=${iFrom}&limit=${nLimit}`)
      if (!bOld) setData(vNew)
    })
    return () => {
      bOld = true
    }
  }, [iProject, sItem, iFrom, nLimit, runLoad])

  function goTo(pPage) {
    setPage(pPage)
    setMore(0)
  }

  if (sError) return <Notice>{sError}</Notice>
  if (!vData) return <p className="edit-item text-muted">{t('loading')}</p>
  if (!vData.Total) return <p className="edit-item text-muted">{t('noHistory')}</p>

  const vPager = {
    nFound: vData.Total, iFrom, iTo: Math.min(vData.Total, iFrom + nLimit), nMore, nSize, iPage, nPages: Math.ceil(vData.Total / nSize), goTo, setMore,
    setSize: (n) => {
      setSize(n)
      goTo(0)
    },
  }
  return (
    <>
      <div className="edit-list">
        {vData.Rows.map((v) => (
          <div key={v.EditId} className="edit-item">
            <div className="edit-top">
              <span>
                <b className="text-ink">{v.Field}</b> {!sItem && v.Id} {t('by', { name: v.User })}
              </span>
              <span>{formatDateTime(v.Time)}</span>
            </div>
            <div className={`break-words whitespace-pre-line ${sItem ? '' : 'line-clamp-2'}`}>
              {v.OldValue && `${v.OldValue} → `}
              {v.NewValue || '–'}
            </div>
          </div>
        ))}
      </div>
      {vData.Total > aSIZES[0] && (
        <div className="edit-pager">
          <Pager vTable={vPager} aSizes={aSIZES} />
        </div>
      )}
    </>
  )
}
