// Satu kategori di halaman Projects. Bisa ditutup, dan project-nya tampil sebagian dulu supaya kategori besar tidak mendorong yang lain jauh ke bawah.
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useSticky } from '../../shared/sticky.js'
import { Button, IconButton } from '../../shared/ui.jsx'
import useMobile from '../../shared/useMobile.js'
import ProjectCard from './ProjectCard.jsx'

const nROWS = 2 // baris kartu yang tampil dulu di laptop (4 kartu per baris)

export default function CategoryGroup({ sName, aRows, bOpen, onToggle, onNew, sHint }) {
  const { t } = usePrefs()
  const nStep = useMobile() ? 4 : 4 * nROWS
  const [nMore, setMore] = useSticky(`more:${sName}`, 0)
  const nLeft = aRows.length - nStep - nMore
  return (
    <section className={`project-group ${aRows.length > 3 ? 'is-4' : `is-${aRows.length}`}`}>
      <div className="project-group-head">
        <button type="button" aria-expanded={bOpen} onClick={onToggle}>
          <Icon sName="down" />
          <h2>{sName}</h2>
          <span className="text-muted">{aRows.length}</span>
        </button>
        {onNew && <IconButton sIcon="plus" sLabel={t('catNewIn', { name: sName })} onClick={onNew} />}
      </div>
      {bOpen && (
        <>
          {sHint && <p className="project-group-hint">{sHint}</p>}
          {aRows.slice(0, nStep + nMore).map((v) => (
            <ProjectCard key={v.ProjectId} v={v} />
          ))}
          {(nLeft > 0 || nMore > 0) && (
            <div className="project-group-more">
              {nLeft > 0 && (
                <Button bSmall sKind="plain" onClick={() => setMore(nMore + nStep)}>
                  {t('showMore', { n: Math.min(nLeft, nStep) })}
                </Button>
              )}
              {nMore > 0 && (
                <Button bSmall sKind="plain" onClick={() => setMore(0)}>
                  {t('showLess')}
                </Button>
              )}
            </div>
          )}
        </>
      )}
    </section>
  )
}
