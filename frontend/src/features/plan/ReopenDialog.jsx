// Membuka lagi fase yang sudah selesai. Persennya kembali mengikuti log sampai dikonfirmasi lagi.
import { usePrefs } from '../../shared/PrefsContext.jsx'
import ConfirmDialog from './ConfirmDialog.jsx'

// Persen dari hasil tes log yang terhubung. Rumusnya sama dengan _from_logs di backend/services/plan/plan_calc.py
// eslint-disable-next-line react/only-export-components
export function logPercent(vPhase) {
  const aTests = vPhase.Logs.filter((v) => v.IsTest)
  const sum = (s) => aTests.reduce((n, v) => n + v[s], 0)
  return { nPassed: sum('Passed'), nTotal: sum('Total'), nOpen: sum('Open'), nPercent: sum('Total') ? Math.min(99, Math.floor((sum('Passed') * 100) / sum('Total'))) : 0 }
}

export default function ReopenDialog({ vPhase, onYes, onClose }) {
  const { t } = usePrefs()
  const v = logPercent(vPhase)
  return (
    <ConfirmDialog sTitle={t('reopenTitle', { phase: vPhase.Name })} sButton={t('reopenYes')} onYes={onYes} onClose={onClose}>
      <p>{vPhase.Mode === 'LOG' ? t('reopenResultsHint', { a: v.nPassed, b: v.nTotal, n: v.nPercent }) : t('reopenHint')}</p>
      {vPhase.Mode === 'LOG' && <p className="text-muted">{t('reopenNote')}</p>}
    </ConfirmDialog>
  )
}
