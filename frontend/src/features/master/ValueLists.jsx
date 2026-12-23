// Isi bagian 2 sampai 4: daftar nilai yang bisa ditambah, diubah, digabung, dihapus
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button } from '../../shared/ui.jsx'

export default function ValueLists({ aLists, vMaster, sFind, sPath, bEdit, bManage, onItem }) {
  const { t } = usePrefs()
  return (
    <div className="master-lists">
      {aLists.map(([sList, sLabel]) => {
        const aValues = vMaster.Values.filter((v) => v.List === sList && v.Value.toLowerCase().includes(sFind))
        return (
          <div key={sList} className="grid content-start gap-2.5">
            <div className="flex items-center justify-between">
              <h3 className="font-bold">{sLabel}</h3>
              {bEdit && (
                <Button bSmall sKind="plain" onClick={() => onItem({ sLabel, sPath, vBody: { list: sList } })}>
                  + {t('add')}
                </Button>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              {aValues.map((v) => (
                <button
                  key={v.ValueId}
                  type="button"
                  className="value-chip"
                  disabled={!bManage || v.Locked}
                  title={v.Locked ? t('valueLocked') : undefined}
                  onClick={() => onItem({ sLabel, sPath: `${sPath}/${v.ValueId}`, sName: v.Value, nUsed: v.Used })}
                >
                  {v.Locked && <Icon sName="lock" />}
                  {v.Value} <span className="text-muted">{v.Used}</span>
                </button>
              ))}
              {!aValues.length && <span className="text-muted">{t(sFind ? 'noMatch' : 'masterNoValue')}</span>}
            </div>
          </div>
        )
      })}
    </div>
  )
}
