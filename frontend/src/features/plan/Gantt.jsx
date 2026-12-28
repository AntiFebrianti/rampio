// =========================
// DAFTAR FASE DAN AKTIVITAS (kiri, tetap terlihat) dengan batang waktunya (kanan, bisa digeser).
// Di HP daftar saja dulu; batang waktunya lewat pilihan Gantt.
// =========================
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useSticky } from '../../shared/sticky.js'
import { Button } from '../../shared/ui.jsx'
import ProgressSelect from './ProgressSelect.jsx'
import { logPercent } from './ReopenDialog.jsx'
import { rangeOf, shortDate, toDay, toIso, vZOOM, weekday } from './workdays.js'

const nFLAG = 185 // ruang untuk label penanda, dalam piksel
const aSTATUS = ['DONE', 'PROGRESS', 'LATE', 'UPCOMING']

function monthsOf(nFrom, nTo) {
  const aOut = []
  for (let n = nFrom; n <= nTo; ) {
    const [y, m] = toIso(n).split('-').map(Number)
    const nNext = Math.min(nTo + 1, Math.round(Date.UTC(y, m, 1) / 86_400_000))
    aOut.push([n, nNext - n, y, m])
    n = nNext
  }
  return aOut
}

export default function Gantt({ sBase, vPlan, vCal, sZoom, bLanes, bEdit, bManage, onPhase, onActivity, onAdd, onProgress }) {
  const { t, sLang } = usePrefs()
  const vBox = useRef(null)
  const vBefore = useRef(new Map()) // persen sebelum dicentang selesai, supaya salah klik bisa dibatalkan
  const [aShut, setShut] = useSticky('shut', [])
  const [nRoom, setRoom] = useState(0) // lebar yang tersedia untuk batang waktunya
  const [nFrom, nTo] = rangeOf(vPlan)
  // Skala Bulan menyesuaikan diri supaya seluruh project mengisi layar
  const nPx = sZoom === 'MONTH' ? Math.max(3, Math.min(vZOOM.WEEK, nRoom / (nTo - nFrom + 1))) : vZOOM[sZoom]
  const nToday = toDay(vPlan.Today)
  const at = (n) => (n - nFrom) * nPx
  const nWidth = at(nTo + 1)
  const bToday = nToday >= nFrom && nToday <= nTo
  // Label kedua penanda tidak pernah bertumpuk atau terpotong. Hari ini menulis ke arah menjauh dari selesai project,
  // dan selesai project menulis ke kiri bila ruang di kanannya habis dan tidak bertemu label hari ini.
  const nEnd = toDay(vPlan.Settings.End)
  const bEndLate = nEnd >= nToday
  const nEndX = at(nEnd + 1)
  const bEndLeft = bToday && !bEndLate ? true : nEndX + nFLAG > nWidth && !(bToday && nEndX - at(nToday) < nFLAG + 10)
  const nLane = Math.max(nWidth, bEndLeft ? 0 : nEndX + nFLAG, bToday && !bEndLate ? at(nToday) + nFLAG : 0)

  useEffect(() => {
    const vWatch = new ResizeObserver(([v]) => setRoom(v.contentRect.width - v.target.querySelector('.gantt-side').offsetWidth - 2))
    vWatch.observe(vBox.current)
    return () => vWatch.disconnect()
  }, [bLanes])

  // Hari ini terlihat begitu dibuka
  const nScroll = bToday ? Math.max(0, at(nToday) - 160) : 0
  useEffect(() => {
    vBox.current.scrollLeft = nScroll
  }, [nScroll, bLanes])

  const aDays = Array.from({ length: nTo - nFrom + 1 }, (_, i) => nFrom + i)
  const aTicks = sZoom === 'MONTH' ? [] : sZoom === 'DAY' ? aDays : aDays.filter((n) => weekday(n) === 0)
  const spanText = (v) => (!v.Start ? t('noDate') : v.Milestone || v.Start === v.End ? shortDate(v.Start, sLang) : `${shortDate(v.Start, sLang)} – ${shortDate(v.End, sLang)}`)

  const toggle = (vKey) => setShut((a) => (a.includes(vKey) ? a.filter((x) => x !== vKey) : [...a, vKey])) // nomor fase atau nama kelompok

  function tick(vPhase, vAct, bOn) {
    const sKey = `${vPhase.PhaseId}-${vAct?.ActId ?? 0}`
    const v = vAct ?? vPhase
    if (bOn) vBefore.current.set(sKey, v.Progress)
    onProgress(vPhase, vAct, bOn ? 100 : (vBefore.current.get(sKey) ?? 0))
  }

  const bar = (v, sKind) => {
    if (!v.Start) return null
    const nLeft = at(toDay(v.Start))
    const sTitle = `${v.Name}: ${v.Start}${v.End !== v.Start ? ` – ${v.End}` : ''}, ${v.Progress}%`
    if (v.Milestone) return <i className={`gantt-mile is-${v.Status}`} style={{ left: nLeft + nPx / 2 }} title={sTitle} />
    const nLong = at(toDay(v.End) + 1) - nLeft
    return (
      <>
        <span className={`gantt-bar ${sKind} is-${v.Status}`} style={{ left: nLeft, width: Math.max(4, nLong) }} title={sTitle}>
          <i style={{ width: `${v.Progress}%` }} />
        </span>
        <small style={{ left: nLeft + nLong + 6 }}>{v.Progress}%</small>
      </>
    )
  }

  // Fase 100% yang sudah lewat hanya bisa diubah Manage. Server menolaknya juga.
  const isShut = (vPhase) => vPhase.Locked && !bManage

  const progress = (vPhase, vAct) => {
    const v = vAct ?? vPhase
    if (v.Milestone) return null
    const bOwn = vAct || (vPhase.Mode === 'OWN' && !vPhase.Locked)
    return bEdit && bOwn && !(isShut(vPhase) && v.Progress >= 100) ? (
      <ProgressSelect className="gantt-done" aria-label={`Progress ${v.Name}`} nValue={v.Progress} onChange={(n) => onProgress(vPhase, vAct, n)} />
    ) : (
      <span className="gantt-done">{v.Progress}%</span>
    )
  }

  const check = (vPhase, vAct) => <input type="checkbox" className="gantt-check" aria-label={t('markDone', { name: (vAct ?? vPhase).Name })} checked={(vAct ?? vPhase).Progress >= 100} title={isShut(vPhase) ? t('phaseShut') : undefined} disabled={!bEdit || (isShut(vPhase) && (vAct ?? vPhase).Progress >= 100)} onChange={(e) => tick(vPhase, vAct, e.target.checked)} />

  return (
    <>
      <div ref={vBox} className={`gantt ${bLanes ? '' : 'is-plain'}`} tabIndex={0} role="region" aria-label="Timeline">
        <div className="gantt-in">
          <div className="gantt-row is-head">
            <div className="gantt-side">
              {t('phaseActivity')}
              <span className="gantt-done">Progress</span>
            </div>
            {bLanes && (
              <div className="gantt-lane" style={{ width: nLane }}>
                {monthsOf(nFrom, nTo).map(([n, nLong, y, m]) => (
                  <span key={n} className="gantt-month" style={{ left: at(n), width: nLong * nPx }}>
                    {nLong * nPx > 44 && <span>{new Date(Date.UTC(y, m - 1, 1)).toLocaleDateString(sLang === 'ID' ? 'id-ID' : 'en-GB', { month: 'short', year: nLong * nPx > 80 ? 'numeric' : undefined, timeZone: 'UTC' })}</span>}
                  </span>
                ))}
                {aTicks.map((n) => (
                  <span key={n} className={`gantt-tick ${n === nToday ? 'is-today' : ''}`} style={{ left: at(n), width: (sZoom === 'DAY' ? 1 : 7) * nPx }}>
                    {Number(toIso(n).slice(8))}
                  </span>
                ))}
                {bToday && (
                  <span className={`gantt-flag is-today ${bEndLate ? 'is-left' : ''}`} style={{ left: at(nToday) + nPx / 2 }}>
                    {t('today')} {shortDate(vPlan.Today, sLang)}
                  </span>
                )}
                <span className={`gantt-flag is-end ${bEndLeft ? 'is-left' : ''}`} style={{ left: nEndX }}>
                  <Icon sName="flag" />
                  {t('projectEnd')} {shortDate(vPlan.Settings.End, sLang)}
                </span>
              </div>
            )}
          </div>
          <div className="relative">
            {bLanes && (
              <div className="gantt-back" style={{ width: nLane }} aria-hidden="true">
                {sZoom !== 'MONTH' && aDays.filter((n) => !vCal.isWork(n)).map((n) => <i key={n} className={vCal.holiday(n) ? 'is-holiday' : ''} style={{ left: at(n), width: nPx }} />)}
                <u style={{ left: at(nEnd + 1) }} />
                <b className="is-end" style={{ left: at(nEnd + 1) }} />
                {bToday && <b className="is-today" style={{ left: at(nToday) + nPx / 2 }} />}
              </div>
            )}
            {vPlan.Phases.map((p, i) => {
              const bShut = aShut.includes(p.PhaseId)
              const vGroup = p.Group && p.Group !== vPlan.Phases[i - 1]?.Group && vPlan.Groups.find((g) => g.Name === p.Group)
              const bHide = aShut.includes(p.Group) // kelompoknya dilipat
              if (bHide && !vGroup) return null
              return (
                <div key={p.PhaseId}>
                  {vGroup && (
                    <div className="gantt-row is-group">
                      <div className="gantt-side">
                        <button type="button" className="gantt-fold" aria-expanded={!bHide} aria-label={vGroup.Name} onClick={() => toggle(vGroup.Name)}>
                          <Icon sName="down" />
                        </button>
                        <div className="gantt-name">
                          <b>{vGroup.Name}</b>
                          <small>{spanText(vGroup)}</small>
                        </div>
                        <span className="gantt-done">{vGroup.Progress}%</span>
                      </div>
                      {bLanes && (
                        <div className="gantt-lane" style={{ width: nLane }}>
                          {bar(vGroup, 'is-group')}
                        </div>
                      )}
                    </div>
                  )}
                  {!bHide && (
                    <>
                  <div className={`gantt-row is-phase ${p.Group ? 'is-in' : ''}`}>
                    <div className="gantt-side">
                      {p.Activities.length > 0 && (
                        <button type="button" className="gantt-fold" aria-expanded={!bShut} aria-label={p.Name} onClick={() => toggle(p.PhaseId)}>
                          <Icon sName="down" />
                        </button>
                      )}
                      {(p.Mode !== 'ACTS' || p.Reopened || p.Locked) && check(p)}
                      <div className="gantt-name">
                        {bManage ? (
                          <button type="button" onClick={() => onPhase(p)}>
                            {p.Name}
                          </button>
                        ) : (
                          <b>{p.Name}</b>
                        )}
                        <small>
                          {spanText(p)}, {t('nDays', { n: p.Days })}
                          {p.Closed && `, ${t('closedBy', { name: p.Closed.By })}`}
                          {p.Closed && logPercent(p).nOpen > 0 && `, ${t('leftOpen', { n: logPercent(p).nOpen })}`}
                          {p.Mode === 'LOG' && p.Status === 'LATE' && <span className="text-danger">, {t('notConfirmed')}</span>}
                          {p.Reopened && <span className="text-danger">, {t('reopened')}</span>}
                        </small>
                        {p.Logs.length > 0 && (
                          <span className="gantt-logs">
                            {p.Logs.map((v) => (
                              <Link key={v.Code} to={`${sBase}/log/${v.Code}`} className={v.Open && !v.IsTest ? 'is-open' : ''}>
                                {v.Name} {!v.Total ? t('logBlank') : v.IsTest ? t('logPassed', { a: v.Passed, b: v.Total }) : t('logOpen', { n: v.Open })}
                              </Link>
                            ))}
                          </span>
                        )}
                      </div>
                      {bEdit && isShut(p) && (
                        <span className="gantt-shut" title={t('phaseShut')}>
                          <Icon sName="lock" />
                        </span>
                      )}
                      {bEdit && !isShut(p) && (
                        <button type="button" className="gantt-add" title={t('actNew', { phase: p.Name })} aria-label={t('actNew', { phase: p.Name })} onClick={() => onAdd(p)}>
                          <Icon sName="plus" />
                        </button>
                      )}
                      {progress(p)}
                    </div>
                    {bLanes && (
                      <div className="gantt-lane" style={{ width: nLane }}>
                        {bar(p, 'is-phase')}
                      </div>
                    )}
                  </div>
                  {!bShut &&
                    p.Activities.map((v) => (
                      <div key={v.ActId} className="gantt-row">
                        <div className={`gantt-side is-act ${p.Group ? 'is-in' : ''}`}>
                          {check(p, v)}
                          <div className="gantt-name">
                            <button type="button" onClick={() => onActivity(p, v)}>
                              {v.Milestone && <Icon sName="flag" />}
                              {v.Name}
                            </button>
                            <small className={v.Status === 'LATE' || v.Outside ? 'text-danger' : ''}>
                              {spanText(v)}
                              {v.Status === 'LATE' && `, ${t('late')}`}
                              {v.Outside && `, ${t('outsideShort')}`}
                              {v.Pic && <span className="text-muted">, {v.Pic}</span>}
                            </small>
                            {(v.Doc || v.Sign) && (
                              <span className="gantt-marks">
                                {v.Doc && <span className="chip chip-blue">{t('isDoc')}</span>}
                                {v.Sign && <span className="chip chip-purple">Sign-off</span>}
                              </span>
                            )}
                          </div>
                          {progress(p, v)}
                        </div>
                        {bLanes && (
                          <div className="gantt-lane" style={{ width: nLane }}>
                            {bar(v, '')}
                          </div>
                        )}
                      </div>
                    ))}
                    </>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      </div>
      <div className="gantt-legend">
        {aSTATUS.map((s) => (
          <span key={s}>
            <i className={`is-${s}`} />
            {t(`plan${s}`)}
          </span>
        ))}
        {vPlan.Phases.some((p) => p.Activities.length > 0) && (
          <Button bSmall sKind="plain" className="ml-auto" onClick={() => setShut(aShut.length ? [] : vPlan.Phases.map((p) => p.PhaseId))}>
            {t(aShut.length ? 'openAll' : 'closeAll')}
          </Button>
        )}
      </div>
    </>
  )
}
