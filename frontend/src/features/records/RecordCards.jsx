// Data sebagai kartu, untuk layar HP
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { missingFields } from './kinds.js'
import { whoEdits } from './whoEdits.js'
import Value from './Value.jsx'

export default function RecordCards({ vKind, vTable, aEditing, onOpen }) {
  const { t } = usePrefs()
  const field = (sKey) => vKind.aFields.find((f) => f.sKey === sKey)
  return (
    <div className="grid gap-3">
      {vTable.aShown.map((v) => {
        const nMissing = missingFields(vKind.aFields, v).length
        return (
          <button key={v.RowId} type="button" className="card record-card" onClick={() => onOpen(v)}>
            <span className="flex w-full items-center justify-between">
              <span>
                <span className="link">{v.Id}</span>
                {v.Files > 0 && (
                  <span className="pic-count">
                    <Icon sName="image" />
                    {v.Files}
                  </span>
                )}
              </span>
              <Value vField={field('Status')} sValue={v.Status} />
            </span>
            <b className="break-words">{v.Title}</b>
            <span className="text-muted">{[v.Application, v.Section, v.Module, v.Tab].filter(Boolean).join(' › ')}</span>
            {v.Simulation && (
              <span className="sim-note">
                <Icon sName="link" />
                {t('simHas')}
              </span>
            )}
            <span className="flex w-full flex-wrap items-center gap-1.5">
              {vKind.aTags.filter((s) => v[s] && field(s)).map((s) => (
                <Value key={s} vField={field(s)} sValue={v[s]} />
              ))}
              <span className="ml-auto text-muted">{vKind.person(v)}</span>
            </span>
            {nMissing > 0 && <span className="chip chip-yellow">{t('missingCount', { n: nMissing })}</span>}
            {whoEdits(aEditing, v, vKind.aFields).map(([sName, sField]) => (
              <span key={`${sName}|${sField}`} className="chip chip-orange">
                {t('isEditing', { name: sName })}
                {sField && `: ${sField}`}
              </span>
            ))}
          </button>
        )
      })}
    </div>
  )
}
