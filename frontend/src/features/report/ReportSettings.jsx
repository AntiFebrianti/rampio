// PENGATURAN REPORT (Manage): hari meeting, logo, dan foto. Tersimpan langsung, dan berlaku untuk laporan berikutnya saja.
import { useRef } from 'react'
import { useOutletContext } from 'react-router-dom'
import { apiDelete, apiPut, apiUpload } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { shrink, usePictures } from './pictures.js'

const aUSES = ['TEAM', 'CLIENT', 'COVER', 'PAGE']

export default function ReportSettings({ sPath, vInfo, setInfo, onClose }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { vUser } = useAuth()
  const { vProject } = useOutletContext()
  const { bBusy, sError, run } = useAction()
  const vInput = useRef({})
  const { vPictures } = usePictures(vProject.ProjectId, Object.values(vInfo.Images).map((v) => v.ImageId))
  const done = (vImages, sUse) => {
    setInfo((v) => ({ ...v, Images: vImages }))
    toast(t('savedWhat', { what: t(`repUse${sUse}`) }))
  }
  const upload = (sUse, vFile) =>
    run(async () => {
      const v = await shrink(vFile, ['COVER', 'PAGE'].includes(sUse))
      if (!v) throw new Error(t('repNotImage'))
      done(await apiUpload(`${sPath}/images/${sUse}?width=${v.nWide}&height=${v.nHigh}`, v.vBlob), sUse)
    })

  return (
    <Modal sTitle={t('repSettings')} onClose={onClose} vFoot={<Button onClick={onClose}>{t('done')}</Button>}>
      <Select sLabel={t('repMeeting')} sHint={t('repMeetingHint')} disabled={bBusy} value={vInfo.MeetingDay} onChange={(e) =>
          run(async () => {
            setInfo(await apiPut(`${sPath}/meeting`, { day: Number(e.target.value) }))
            toast(t('savedWhat', { what: t('repMeeting') }))
          })}>
        {t('dayNames').split(',').map((s, n) => (
          <option key={s} value={n}>
            {s}
          </option>
        ))}
      </Select>
      {aUSES.map((s) => {
        const vPic = vInfo.Images[s]
        const bMay = s !== 'TEAM' || vUser.Role === 'ADMIN'
        return (
          <div key={s} className="report-image">
            <div className="report-thumb">{vPic && vPictures[vPic.ImageId] ? <img src={vPictures[vPic.ImageId]} alt={t(`repUse${s}`)} /> : <span className="text-muted">{t('repNoImage')}</span>}</div>
            <div className="min-w-0 flex-1">
              <b>{t(`repUse${s}`)}</b>
              <p className="field-hint">{t(bMay ? `repUse${s}Hint` : 'repTeamOnly')}</p>
              {bMay && (
                <div className="mt-2 flex flex-wrap gap-2">
                  <input ref={(v) => (vInput.current[s] = v)} type="file" accept="image/png,image/jpeg,image/webp" hidden aria-label={t(`repUse${s}`)} onChange={(e) => {
                      const vFile = e.target.files[0]
                      e.target.value = ''
                      if (vFile) upload(s, vFile)
                    }} />
                  <Button bSmall sKind="plain" disabled={bBusy} onClick={() => vInput.current[s].click()}>
                    {t(vPic ? 'repReplace' : 'repUpload')}
                  </Button>
                  {vPic && (
                    <Button bSmall sKind="danger" disabled={bBusy} onClick={() => run(async () => done(await apiDelete(`${sPath}/images/${s}`), s))}>
                      {t('delete')}
                    </Button>
                  )}
                </div>
              )}
            </div>
          </div>
        )
      })}
      <Notice>{sError}</Notice>
    </Modal>
  )
}
