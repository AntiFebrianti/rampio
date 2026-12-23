// Putaran retest yang sudah lewat. Putaran yang sedang berjalan ada di field form.
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { vRETEST_STATUS } from './testFields.js'
import Value from './Value.jsx'

export default function Rounds({ aRounds }) {
  const { t } = usePrefs()
  if (!aRounds?.length) return null
  return (
    <div className="rounds">
      <table className="table">
        <thead>
          <tr>
            {['Round', 'Fixed By', 'Retest By', 'Result', 'Note'].map((s) => (
              <th key={s}>{s}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {aRounds.map((v, i) => (
            <tr key={i}>
              <td>{i + 1}</td>
              <td>
                {v.FixedBy}
                <br />
                <span className="text-muted">{v.FixedDate}</span>
              </td>
              <td>
                {v.RetestBy}
                <br />
                <span className="text-muted">{v.RetestDate}</span>
              </td>
              <td>
                <Value vField={{ vColors: vRETEST_STATUS }} sValue={v.Result} />
              </td>
              <td className="whitespace-pre-line">{v.RetestNote}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="p-3 text-muted">{t('roundNow', { n: aRounds.length + 1 })}</p>
    </div>
  )
}
