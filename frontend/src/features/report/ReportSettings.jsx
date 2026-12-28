// =========================
// PROPERTIES > REPORT. Atas: milik project ini (hari meeting, logo client). Bawah: satu untuk semua project (logo tim, gambar tiap template), hanya Admin.
// Tersimpan langsung. Report yang sudah ditandai terkirim tetap memakai gambar lamanya.
// =========================
import { useCallback, useEffect, useRef, useState } from 'react'
import { apiDelete, apiFetch, apiPut, apiUpload } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import ConfirmDialog from '../plan/ConfirmDialog.jsx'
import CropDialog from './CropDialog.jsx'
import { usePictures } from './pictures.js'
import { vTEMPLATES } from './themes.js'

export default function ReportSettings({ vProject }) {
  const { t } = usePrefs()
  const toast = useToast()
  const { bAdmin } = useAuth()
  const { bBusy, sError, run } = useAction()
  const { sError: sLoad, runLoad } = useAction()
  const [vInfo, setInfo] = useState(null)
  const [vCrop, setCrop] = useState(null) // { sUse, sName, vPic }
  const [vDrop, setDrop] = useState(null) // { sUse, sName }
  const vInput = useRef(null)
  const vPick = useRef(null) // gambar mana yang sedang dipilih filenya
  const sPath = `/projects/${vProject.ProjectId}/reports`
  const load = useCallback(() => runLoad(async () => setInfo(await apiFetch(sPath))), [runLoad, sPath])
  useEffect(() => {
    load()
  }, [load])
  const { vPictures } = usePictures(vProject.ProjectId, Object.values(vInfo?.Images ?? {}).map((v) => v.ImageId))

  const done = (vImages, sName) => {
    setInfo((v) => ({ ...v, Images: vImages }))
    toast(t('savedWhat', { what: sName }))
  }
  const choose = (sUse, sName) => {
    vPick.current = { sUse, sName }
    vInput.current.click()
  }
  const open = (vFile) =>
    run(async () => {
      const vPic = await createImageBitmap(vFile).catch(() => null)
      if (!vPic) throw new Error(t('repNotImage'))
      setCrop({ ...vPick.current, vPic })
    })

  const hide = (sTemplate, bHide) =>
    run(async () => {
      const aShown = await apiPut(`${sPath}/templates`, { template: sTemplate, hide: bHide })
      setInfo((v) => ({ ...v, Templates: aShown }))
      toast(t(bHide ? 'repHidden' : 'repShown', { name: vTEMPLATES[sTemplate] }))
    })

  if (!vInfo) return sLoad ? <Notice>{sLoad}</Notice> : <p className="text-muted">{t('loading')}</p>

  const picture = (sUse, sName, sHint, bMay) => {
    const vPic = vInfo.Images[sUse]
    return (
      <div key={sUse} className="report-image">
        <div className={`report-thumb ${sUse.includes('_') ? 'is-photo' : ''}`}>
          {vPic && vPictures[vPic.ImageId] ? <img src={vPictures[vPic.ImageId]} alt={sName} /> : <span className="text-muted">{t('repNoImage')}</span>}
        </div>
        <div className="min-w-0">
          <b>{sName}</b>
          <p className="field-hint">{sHint}</p>
          {bMay && (
            <div className="mt-2 flex flex-wrap gap-2">
              <Button bSmall sKind="plain" disabled={bBusy} onClick={() => choose(sUse, sName)}>
                {t(vPic ? 'repReplace' : 'repUpload')}
              </Button>
              {vPic && (
                <Button bSmall sKind="danger" disabled={bBusy} onClick={() => setDrop({ sUse, sName })}>
                  {t('delete')}
                </Button>
              )}
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="report-set">
      <section className="card report-box">
        <div className="report-box-head">
          <h2>{t('repThis', { name: vProject.Name })}</h2>
          <p>{t('repThisHint')}</p>
        </div>
        <div className="report-box-body">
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
          {picture('CLIENT', t('repUseCLIENT'), t('repUseCLIENTHint'), true)}
        </div>
      </section>

      <section className="card report-box">
        <div className="report-box-head">
          <h2>{t('repAll')}</h2>
          <p>{t(bAdmin ? 'repAllHint' : 'repAllView')}</p>
        </div>
        <div className="report-box-body">
          <Notice sType="warn">{t('repAllWarn')}</Notice>
          {picture('TEAM', t('repUseTEAM'), t('repUseTEAMHint'), bAdmin)}
        </div>
      </section>

      <div className="report-wide">
        <h2 className="text-lg font-bold">{t('repPerTemplate')}</h2>
        <p className="text-muted">{t('repPerTemplateHint')}</p>
      </div>
      {Object.entries(vTEMPLATES).filter(([s]) => bAdmin || vInfo.Templates.includes(s)).map(([s, sTemplate]) => (
        <section key={s} className="card report-box">
          <div className="report-box-head">
            <h2>Template {sTemplate}</h2>
            {bAdmin && (
              <label className="template-switch">
                <input type="checkbox" className="switch" checked={vInfo.Templates.includes(s)} disabled={bBusy || (vInfo.Templates.length === 1 && vInfo.Templates[0] === s)} onChange={(e) => hide(s, !e.target.checked)} />
                {t(vInfo.Templates.includes(s) ? 'repShow' : 'repHide')}
              </label>
            )}
          </div>
          <div className="report-box-body">
            {picture(`COVER_${s}`, `${t('repUseCOVER')} ${sTemplate}`, t(`repCover${s}`), bAdmin)}
            {picture(`END_${s}`, `${t('repUseEND')} ${sTemplate}`, t('repEndHint'), bAdmin)}
            {picture(`PAGE_${s}`, `${t('repUsePAGE')} ${sTemplate}`, t('repUsePAGEHint'), bAdmin)}
          </div>
        </section>
      ))}
      {sError && (
        <div className="report-wide">
          <Notice>{sError}</Notice>
        </div>
      )}

      <input ref={vInput} type="file" accept="image/png,image/jpeg,image/webp" hidden aria-label={t('repUpload')} onChange={(e) => {
          const vFile = e.target.files[0]
          e.target.value = ''
          if (vFile) open(vFile)
        }} />
      {vCrop && (
        <CropDialog sTitle={vCrop.sName} vPic={vCrop.vPic} bPhoto={vCrop.sUse.includes('_')} bPage={vCrop.sUse.startsWith('PAGE_')} onClose={() => setCrop(null)}
          onSave={async (v) => done(await apiUpload(`${sPath}/images/${vCrop.sUse}?width=${v.nWide}&height=${v.nHigh}`, v.vBlob), vCrop.sName)} />
      )}
      {vDrop && (
        <ConfirmDialog sTitle={t('deleteTitle', { id: vDrop.sName })} sButton={t('delete')} onYes={() => run(async () => done(await apiDelete(`${sPath}/images/${vDrop.sUse}`), vDrop.sName))} onClose={() => setDrop(null)}>
          <p>{t(vDrop.sUse === 'CLIENT' ? 'repDropOne' : 'repDropAll')}</p>
        </ConfirmDialog>
      )}
    </div>
  )
}
