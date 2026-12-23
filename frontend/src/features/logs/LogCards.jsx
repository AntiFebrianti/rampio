// =========================
// RINGKASAN SEMUA LOG DI OVERVIEW: satu baris total, lalu satu kartu per log dengan lingkaran kemajuan
// =========================
import { Link } from 'react-router-dom'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { aGROUPS, logStats, passRate, sumStats } from './logStats.js'
import { vLOG_LOOK } from './logTypes.js'

const nRADIUS = 30
const nROUND = 2 * Math.PI * nRADIUS
const nGAP = 2

// Lingkaran yang terbagi menurut kelompok status. Potongan sangat kecil tetap terlihat (minimal 2px).
function Ring({ vStats, nTotal }) {
  const aParts = aGROUPS.filter((g) => vStats[g.sKey] > 0)
  const nSpace = aParts.length > 1 ? nGAP : 0
  const lengthOf = (n) => (n / nTotal) * nROUND
  return (
    <svg viewBox="0 0 76 76" className="log-ring" aria-hidden="true">
      <circle cx="38" cy="38" r={nRADIUS} className="ring-empty" />
      {aParts.map((g, i) => {
        const nLong = lengthOf(vStats[g.sKey])
        const nStart = lengthOf(aParts.slice(0, i).reduce((n, x) => n + vStats[x.sKey], 0))
        return <circle key={g.sKey} cx="38" cy="38" r={nRADIUS} className={`ring-${g.sColor}`} strokeDasharray={`${Math.max(2, nLong - nSpace)} ${nROUND}`} strokeDashoffset={-nStart} />
      })}
    </svg>
  )
}

function LogCard({ vLog, sCode }) {
  const { t } = usePrefs()
  const vStats = logStats(vLog)
  const nRate = passRate(vStats)
  return (
    <Link to={`/p/${sCode}/log/${vLog.Code}`} className="card log-card">
      <span className="log-card-head">
        <span className="log-icon">
          <Icon sName={vLOG_LOOK[vLog.Type].sIcon} />
        </span>
        <b className="min-w-0 flex-1 truncate" title={vLog.Name}>
          {vLog.Name}
        </b>
        <span className="chip chip-gray">{vLOG_LOOK[vLog.Type].sText}</span>
      </span>
      {vLog.Total === 0 && <span className="log-none">{t('logEmpty')}</span>}
      {vLog.Total > 0 && (
        <span className="log-card-body">
          <span className="log-rate">
            <Ring vStats={vStats} nTotal={vLog.Total} />
            <span>
              <b>{nRate === null ? '–' : `${nRate}%`}</b>
              <small>PASSED</small>
            </span>
          </span>
          <span className="log-rows">
            {aGROUPS.filter((g) => vStats[g.sKey] > 0 || ['nPassed', 'nProblem', 'nWaiting'].includes(g.sKey)).map((g) => (
              <span key={g.sKey} className={vStats[g.sKey] ? '' : 'is-zero'}>
                <i className={`dot dot-${g.sColor}`} />
                {t(g.sText)}
                <b>{vStats[g.sKey]}</b>
              </span>
            ))}
            <span className="log-total">
              Total <b>{vLog.Total}</b>
            </span>
          </span>
        </span>
      )}
    </Link>
  )
}

export default function LogCards({ aLogs, sCode }) {
  const { t } = usePrefs()
  const vSum = sumStats(aLogs.map(logStats))
  const nTotal = aLogs.reduce((n, v) => n + v.Total, 0)
  const nOpen = vSum.nProblem + vSum.nWaiting
  const aShown = aGROUPS.filter((g) => vSum[g.sKey] > 0)
  return (
    <section className="grid gap-3">
      {nTotal > 0 && (
        <div className="card log-summary">
          <p>{nOpen ? <><b>{nOpen}</b> {t('totalOpen')} <b>{vSum.nWaiting}</b> {t('totalWaiting')}</> : t('totalClear')}</p>
          <div className="log-bar" role="img" aria-label={aShown.map((g) => `${t(g.sText)} ${vSum[g.sKey]}`).join(', ')}>
            {aShown.map((g) => (
              <i key={g.sKey} className={`dot-${g.sColor}`} style={{ flexGrow: vSum[g.sKey] }} title={`${t(g.sText)}: ${vSum[g.sKey]}`} />
            ))}
          </div>
          <p className="log-legend">
            {aShown.map((g) => (
              <span key={g.sKey}>
                <i className={`dot dot-${g.sColor}`} />
                {t(g.sText)} <b>{vSum[g.sKey]}</b>
              </span>
            ))}
          </p>
        </div>
      )}
      <div className="log-grid">
        {aLogs.map((v) => (
          <LogCard key={v.Code} vLog={v} sCode={sCode} />
        ))}
      </div>
    </section>
  )
}
