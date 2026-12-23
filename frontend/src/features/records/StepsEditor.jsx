// =========================
// TEST STEPS: List, Description, atau List + Description
// =========================
import { useState } from 'react'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button, IconButton } from '../../shared/ui.jsx'
import { joinSteps, parseSteps } from './steps.js'

const aMODES = [['LIST', 'List'], ['TEXT', 'Description'], ['BOTH', 'List + Description']]

export default function StepsEditor({ sValue, onChange, disabled }) {
  const { t } = usePrefs()
  const [vSteps, setSteps] = useState(() => parseSteps(sValue))

  function change(pNew) {
    const v = { ...vSteps, ...pNew }
    setSteps(v)
    onChange(joinSteps(v))
  }

  const setItem = (i, s) => change({ aList: vSteps.aList.map((x, n) => (n === i ? s : x)) })
  const add = () => change({ aList: [...vSteps.aList, ''] })

  return (
    <div className="field">
      <span className="font-semibold">Test Steps</span>
      <div className="segmented" role="group" aria-label="Test Steps">
        {aMODES.map(([s, sText]) => (
          <button key={s} type="button" disabled={disabled} aria-pressed={vSteps.sMode === s} onClick={() => change({ sMode: s })}>
            {sText}
          </button>
        ))}
      </div>
      {vSteps.sMode !== 'TEXT' && (
        <>
          <ol className="steps">
            {vSteps.aList.map((s, i) => (
              <li key={i}>
                <span>{i + 1}.</span>
                <input
                  className="field-input"
                  aria-label={`Step ${i + 1}`}
                  value={s}
                  disabled={disabled}
                  autoFocus={i > 0 && !s && i === vSteps.aList.length - 1}
                  onChange={(e) => setItem(i, e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key !== 'Enter') return
                    e.preventDefault() // Enter = langkah berikutnya, bukan simpan
                    if (s.trim() && i === vSteps.aList.length - 1) add()
                  }}
                />
                {!disabled && vSteps.aList.length > 1 && (
                  <IconButton sIcon="close" sLabel={`${t('removeStep')} ${i + 1}`} onClick={() => change({ aList: vSteps.aList.filter((_, n) => n !== i) })} />
                )}
              </li>
            ))}
          </ol>
          {!disabled && (
            <Button bSmall sKind="plain" className="w-fit" onClick={add}>
              <Icon sName="plus" />
              {t('addStep')}
            </Button>
          )}
        </>
      )}
      {vSteps.sMode !== 'LIST' && (
        <textarea className="field-input" rows={3} aria-label="Description" value={vSteps.sDescription} disabled={disabled} onChange={(e) => change({ sDescription: e.target.value })} />
      )}
    </div>
  )
}
