// Jumlah baris, tampilkan lebih banyak / sedikit, sebelumnya / berikutnya
import { usePrefs } from '../PrefsContext.jsx'
import { Button } from '../ui.jsx'

export default function Pager({ vTable, aSizes = [10, 25, 50, 100] }) {
  const { t } = usePrefs()
  const nLeft = vTable.nFound - vTable.iTo
  return (
    <div className="pager">
      {(nLeft > 0 || vTable.nMore > 0) && (
        <div className="pager-more">
          {nLeft > 0 && (
            <Button bSmall sKind="plain" onClick={() => vTable.setMore(vTable.nMore + vTable.nSize)}>
              {t('showMore', { n: Math.min(nLeft, vTable.nSize) })}
            </Button>
          )}
          {vTable.nMore > 0 && (
            <Button bSmall sKind="plain" onClick={() => vTable.setMore(0)}>
              {t('showLess')}
            </Button>
          )}
        </div>
      )}
      <label className="flex items-center gap-2">
        {t('perPage')}
        <select className="field-input w-auto" value={vTable.nSize} onChange={(e) => vTable.setSize(Number(e.target.value))}>
          {aSizes.map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
      </label>
      <span className="text-muted">{t('rowsOf', { a: vTable.nFound ? vTable.iFrom + 1 : 0, b: vTable.iTo, n: vTable.nFound })}</span>
      <span className="ml-auto flex items-center gap-2">
        <Button bSmall sKind="plain" disabled={!vTable.iPage} onClick={() => vTable.goTo(vTable.iPage - 1)}>
          {t('previous')}
        </Button>
        {vTable.iPage + 1} / {vTable.nPages}
        <Button bSmall sKind="plain" disabled={vTable.iPage + 1 >= vTable.nPages} onClick={() => vTable.goTo(vTable.iPage + 1)}>
          {t('next')}
        </Button>
      </span>
    </div>
  )
}
