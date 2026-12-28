// =========================
// MEMILIH PERIODE, lalu memuat isinya. Setiap periode punya konsep sendiri, jadi formnya dibuat ulang saat periodenya diganti.
// =========================
import { useCallback, useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { apiFetch } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useSticky } from '../../shared/sticky.js'
import { Button, Field, Notice, Select } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { isDate, shortDate, toDay } from '../plan/workdays.js'
import { NoPlan } from './notices.jsx'
import { lastMonth, lastWorkday, meetings, monthOf, nMAX_WEEKS, weekOf } from './period.js'
import PeriodReport from './PeriodReport.jsx'
import { draftSaved } from './useDraft.js'

const vWEEKDAYS = { Workdays: [0, 1, 2, 3, 4], Holidays: [] }

export default function PeriodPage({ sType, sPath, vInfo, setInfo }) {
  const { t, sLang } = usePrefs()
  const { vProject } = useOutletContext()
  const { sError, runLoad } = useAction()
  const { Today: sToday, MeetingDay, Sent } = vInfo
  const vMeet = meetings(sToday, MeetingDay)
  const [sPicked, setMeeting] = useSticky('meeting', '')
  const sMeeting = vMeet.aDays.includes(sPicked) ? sPicked : vMeet.sDefault // hari meeting bisa baru saja diganti
  const [nWeeks, setWeeks] = useSticky(`${sType}:weeks`, 1)
  const [sDay, setDay] = useSticky('day', () => lastWorkday(sToday, vWEEKDAYS))
  const [sMonth, setMonth] = useSticky('month', () => lastMonth(sToday))
  const [sYear, setYear] = useSticky('year', () => String(Number(sToday.slice(0, 4)) - 1))
  const [aCustom, setCustom] = useSticky('custom', () => [`${sToday.slice(0, 7)}-01`, sToday])
  const [vData, setData] = useState(null)

  const [sFrom, sTo] = {
    DAILY: () => [sDay, sDay],
    WEEKLY: () => weekOf(sMeeting, nWeeks),
    MONTHLY: () => (/^\d{4}-\d\d$/.test(sMonth) ? monthOf(sMonth) : ['', '']),
    YEARLY: () => [`${sYear}-01-01`, `${sYear}-12-31`],
    CUSTOM: () => aCustom,
  }[sType]()
  const nDays = isDate(sFrom) && isDate(sTo) ? toDay(sTo) - toDay(sFrom) : -1
  const bOk = nDays >= 0 && nDays <= 800 && sFrom <= sToday

  const load = useCallback(
    () =>
      runLoad(async () => {
        await draftSaved()
        const v = await apiFetch(`${sPath}/data?type=${sType}&from=${sFrom}&to=${sTo}`)
        setData({ ...v, sKey: `${sFrom}/${sTo}/${Date.now()}` })
      }),
    [runLoad, sPath, sType, sFrom, sTo],
  )
  useEffect(() => {
    if (bOk) load()
  }, [load, bOk])

  // Minggu yang meetingnya batal: laporannya belum ada di antara laporan terakhir dan periode ini
  const sLastTo = sType === 'WEEKLY' ? Sent.filter((v) => v.Type === 'WEEKLY' && v.To < sFrom).map((v) => v.To).sort().at(-1) : undefined
  const nMissed = sLastTo ? Math.floor((toDay(sFrom) - toDay(sLastTo) - 1) / 7) : 0
  const bShown = bOk && vData?.From === sFrom && vData?.To === sTo

  return (
    <>
      <div className="report-period">
        {sType === 'DAILY' && <Field sLabel={t('repDay')} type="date" max={sToday} value={sDay} onChange={(e) => setDay(e.target.value)} />}
        {sType === 'WEEKLY' && (
          <>
            <Select sLabel={t('repMeetingDate')} value={sMeeting} onChange={(e) => setMeeting(e.target.value)}>
              {vMeet.aDays.map((s) => (
                <option key={s} value={s}>
                  {shortDate(s, sLang, true)}
                </option>
              ))}
            </Select>
            <Select sLabel={t('repWeeks')} value={nWeeks} onChange={(e) => setWeeks(Number(e.target.value))}>
              {Array.from({ length: nMAX_WEEKS }, (_, i) => (
                <option key={i} value={i + 1}>
                  {t(i ? 'repWeekMany' : 'repWeekOne', { n: i + 1 })}
                </option>
              ))}
            </Select>
          </>
        )}
        {sType === 'MONTHLY' && <Field sLabel={t('repMonth')} type="month" max={sToday.slice(0, 7)} placeholder="2026-12" value={sMonth} onChange={(e) => setMonth(e.target.value)} />}
        {sType === 'YEARLY' && (
          <Select sLabel={t('repYear')} value={sYear} onChange={(e) => setYear(e.target.value)}>
            {Array.from({ length: 6 }, (_, i) => String(Number(sToday.slice(0, 4)) - i)).map((s) => (
              <option key={s}>{s}</option>
            ))}
          </Select>
        )}
        {sType === 'CUSTOM' && (
          <>
            <Field sLabel={t('dateFrom')} type="date" value={aCustom[0]} onChange={(e) => setCustom([e.target.value, aCustom[1]])} />
            <Field sLabel={t('dateTo')} type="date" min={aCustom[0]} value={aCustom[1]} onChange={(e) => setCustom([aCustom[0], e.target.value])} />
          </>
        )}
        {bOk && (
          <p className="text-muted">
            {t('repCovers')} <b className="text-ink">{sFrom === sTo ? shortDate(sTo, sLang, true) : `${shortDate(sFrom, sLang, true)} – ${shortDate(sTo, sLang, true)}`}</b>
          </p>
        )}
      </div>
      {!bOk && <Notice sType="warn">{t('repBadPeriod')}</Notice>}
      {nMissed > 0 && nWeeks + nMissed <= nMAX_WEEKS && (
        <p className="notice notice-info">
          {t('repMissed', { n: nMissed, date: shortDate(sLastTo, sLang, true) })}{' '}
          <button type="button" className="link" onClick={() => setWeeks(nWeeks + nMissed)}>
            {t('repCombine', { n: nWeeks + nMissed })}
          </button>
        </p>
      )}
      {sError && (
        <div className="flex flex-wrap items-center gap-3">
          <Notice>{sError}</Notice>
          <Button sKind="plain" onClick={load}>
            {t('retry')}
          </Button>
        </div>
      )}
      {bOk && !bShown && !sError && <p className="text-muted">{t('loading')}</p>}
      {bShown && !vData.Plan.Phases.length && <NoPlan vPlan={vData.Plan} />}
      {bShown && vData.Plan.Phases.length > 0 && <PeriodReport key={vData.sKey} {...{ sPath, vData, vInfo, setInfo, vProject }} onReload={load} />}
    </>
  )
}
