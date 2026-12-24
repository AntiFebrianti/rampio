// Log yang terhubung ke sebuah fase, dan log baru yang dibuat bersamanya. Satu log hanya bisa berada di satu fase.
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Field, Select } from '../../shared/ui.jsx'

const aNEW = [['OTHER', 'Checkpoint, Training, ...'], ['SIT', 'SIT'], ['UAT_INT', 'UAT Internal'], ['UAT_EXT', 'UAT External'], ['SUPPORT', 'Hypercare / Support'], ['UT', 'UT (Unit Test)']]

export default function PhaseLogs({ vPlan, iPhase, aLogs, aPicked, setPicked, vNew, setNew, sPhase }) {
  const { t } = usePrefs()
  const inPhase = (sCode) => vPlan.Phases.find((p) => p.PhaseId !== iPhase && p.Logs.some((v) => v.Code === sCode))
  const toggle = (s) => setPicked(aPicked.includes(s) ? aPicked.filter((x) => x !== s) : [...aPicked, s])
  return (
    <div className="field">
      <span className="plan-label">{t('phaseLogs')}</span>
      <p className="field-hint">{t('phaseLogsHint')}</p>
      <div className="plan-logs">
        {aLogs.map((v) => {
          const vOther = inPhase(v.Code)
          return (
            <label key={v.Code} className="check">
              <input type="checkbox" checked={aPicked.includes(v.Code)} onChange={() => toggle(v.Code)} />
              <span>
                {v.Name}
                {vOther && <span className="block text-[13px] text-muted">{t('nowIn', { phase: vOther.Name })}</span>}
              </span>
            </label>
          )
        })}
      </div>
      <Select sLabel={t('logTogether')} value={vNew.sType} onChange={(e) => setNew({ ...vNew, sType: e.target.value })}>
        <option value="">{t('logNone')}</option>
        {aNEW.map(([s, sText]) => (
          <option key={s} value={s}>
            {sText}
          </option>
        ))}
      </Select>
      {vNew.sType && <Field sLabel={t('logName')} maxLength={40} value={vNew.sName ?? sPhase} onChange={(e) => setNew({ ...vNew, sName: e.target.value })} />}
    </div>
  )
}
