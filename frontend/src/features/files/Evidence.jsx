// Kedua kelompok gambar di form: bukti masalah, lalu bukti perbaikan setelah datanya masuk tahap perbaikan
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import EvidenceBox from './EvidenceBox.jsx'

export default function Evidence({ sPath, vRow, bFix, bFixed, bEdit, bManage, aPending, setPending, onCount }) {
  const { t } = usePrefs()
  const iRow = vRow?.RowId
  const [aFiles, setFiles] = useState([])
  const [sPicked, setPicked] = useState(null) // kotak tujuan Ctrl+V; null = mengikuti tahap datanya
  const { sError, runLoad } = useAction()
  const bShowFix = bFix || aFiles.some((v) => v.Group === 'FIX')
  const sActive = sPicked ?? (bFixed ? 'FIX' : 'PROBLEM') // sebelum DONE, yang ditempel biasanya masih bukti masalahnya

  useEffect(() => {
    if (iRow) runLoad(async () => setFiles(await apiFetch(`${sPath}/${iRow}/files`)))
  }, [iRow, sPath, runLoad])

  function changed(pFiles) {
    setFiles(pFiles)
    onCount(iRow, pFiles.length)
  }

  const vProps = { sPath, iRow, sId: vRow?.Id, aFiles, setFiles: changed, aPending, setPending, bEdit, bManage }
  return (
    <>
      <Notice>{sError}</Notice>
      <EvidenceBox {...vProps} sGroup="PROBLEM" sTitle={t('picProblem')} bActive={sActive === 'PROBLEM'} onActive={() => setPicked('PROBLEM')} />
      {bShowFix && <EvidenceBox {...vProps} sGroup="FIX" sTitle={t('picFix')} bActive={sActive === 'FIX'} onActive={() => setPicked('FIX')} />}
    </>
  )
}
