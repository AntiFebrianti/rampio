// =========================
// PROJECTS: halaman pertama setelah masuk, terpisah per kategori. Project harus dipilih sebelum menu lain bisa dibuka.
// Kategori dengan sedikit project berbagi baris, supaya sisi kanan layar tidak kosong. Kategori tanpa project tidak tampil.
// =========================
import { useMemo, useState } from 'react'
import { useAuth } from '../../shared/AuthContext.jsx'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { readLocal, writeLocal } from '../../shared/storage.js'
import { Button, IconButton, Notice } from '../../shared/ui.jsx'
import CategoryDialog from './CategoryDialog.jsx'
import DatabaseNotice from './DatabaseNotice.jsx'
import { groupProjects, sNONE, vSORTS } from './groups.js'
import NewProjectDialog from './NewProjectDialog.jsx'
import ProjectCard from './ProjectCard.jsx'
import ProjectTable from './ProjectTable.jsx'
import Trash from './Trash.jsx'

// Pilihan yang diingat di browser ini
function useSaved(sKey, aAllowed) {
  const sSaved = readLocal(sKey)
  const [s, set] = useState(aAllowed.includes(sSaved) ? sSaved : aAllowed[0])
  return [s, (x) => { set(x); writeLocal(sKey, x) }]
}

export default function ProjectsPage() {
  const { t } = usePrefs()
  const { bAdmin } = useAuth()
  const { aProjects, sError, load } = useProjects()
  const [vNew, setNew] = useState(null) // { sCategory }
  const [bCats, setCats] = useState(false)
  const [sQuery, setQuery] = useState('')
  const [sPick, setPick] = useState('')
  const [sSort, setSort] = useSaved('DFM_PROJ_SORT', Object.keys(vSORTS))
  const [sView, setView] = useSaved('DFM_PROJ_VIEW', ['CARDS', 'TABLE'])
  const bEmpty = aProjects?.length === 0
  const aAll = useMemo(() => groupProjects(aProjects ?? [], '', 'NAME'), [aProjects])
  const aFound = useMemo(() => groupProjects(aProjects ?? [], sQuery, sSort), [aProjects, sQuery, sSort])
  const sOnly = aAll.some((v) => v.Id === sPick) ? sPick : '' // kategorinya bisa sudah kosong
  const aShown = sOnly ? aFound.filter((v) => v.Id === sOnly) : aFound
  const catName = (v) => (v.Id === sNONE ? t('catNone') : v.Name)

  return (
    <main className="page">
      <div className="page-head">
        <div className="min-w-0">
          <h1 className="page-title">{t(bEmpty ? 'noProjects' : 'chooseProject')}</h1>
          <p className="text-muted">{t(!bEmpty ? 'chooseHint' : bAdmin ? 'noProjectsAdmin' : 'noProjectsMember')}</p>
        </div>
        {bAdmin && (
          <div className="page-actions">
            <Trash />
            <Button sKind="plain" onClick={() => setCats(true)}>
              <Icon sName="gear" />
              {t('categories')}
            </Button>
            <Button onClick={() => setNew({ sCategory: sOnly === sNONE ? '' : sOnly })}>
              <Icon sName="plus" />
              {t('newProject')}
            </Button>
          </div>
        )}
      </div>
      {bAdmin && <DatabaseNotice />}
      {sError && (
        <div className="flex flex-wrap items-center gap-3">
          <Notice>{sError}</Notice>
          <Button sKind="plain" onClick={load}>
            {t('retry')}
          </Button>
        </div>
      )}
      {!aProjects && !sError && <p className="text-muted">{t('loading')}</p>}
      {aProjects && !bEmpty && (
        <div className="project-tools">
          {sView === 'CARDS' && (
            <>
              <input type="search" className="field-input md:w-72" placeholder={t('catFind')} aria-label={t('catFind')} value={sQuery} onChange={(e) => setQuery(e.target.value)} />
              {aAll.length > 1 && (
                <div className="project-chips" role="group" aria-label={t('category')}>
                  {[{ Id: '' }, ...aAll].map((v) => (
                    <button key={v.Id} type="button" aria-pressed={sOnly === v.Id} onClick={() => setPick(v.Id)}>
                      {v.Id ? catName(v) : t('ntAll')}
                    </button>
                  ))}
                </div>
              )}
            </>
          )}
          <div className="flex items-center gap-2.5 md:ml-auto">
            {sView === 'CARDS' && (
              <select className="field-input w-auto" aria-label={t('catSort')} value={sSort} onChange={(e) => setSort(e.target.value)}>
                {Object.keys(vSORTS).map((s) => (
                  <option key={s} value={s}>
                    {t(`catSort${s}`)}
                  </option>
                ))}
              </select>
            )}
            <div className="segmented" role="group" aria-label={t('catView')}>
              {[['CARDS', 'overview'], ['TABLE', 'menu']].map(([s, sIcon]) => (
                <button key={s} type="button" aria-pressed={sView === s} aria-label={t(`catView${s}`)} title={t(`catView${s}`)} onClick={() => setView(s)}>
                  <Icon sName={sIcon} />
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
      {aProjects && !bEmpty && sView === 'TABLE' && <ProjectTable aProjects={aProjects} />}
      {aProjects && !bEmpty && sView === 'CARDS' && (
        <div className="project-groups">
          {aShown.map((g) => (
            <section key={g.Id} className={`project-group ${g.aRows.length > 3 ? 'is-4' : `is-${g.aRows.length}`}`}>
              <div className="project-group-head">
                <Icon sName="folder" />
                <h2>{catName(g)}</h2>
                <span className="text-muted">{g.aRows.length}</span>
                {bAdmin && g.Id !== sNONE && <IconButton sIcon="plus" sLabel={t('catNewIn', { name: g.Name })} onClick={() => setNew({ sCategory: g.Id })} />}
              </div>
              {bAdmin && g.Id === sNONE && <p className="project-group-hint">{t('catNoneHint')}</p>}
              {g.aRows.map((v) => (
                <ProjectCard key={v.ProjectId} v={v} />
              ))}
            </section>
          ))}
        </div>
      )}
      {aProjects && !bEmpty && sView === 'CARDS' && !aShown.length && <p className="text-muted">{t('catNoMatch')}</p>}
      {vNew && <NewProjectDialog sCategory={vNew.sCategory} onClose={() => setNew(null)} />}
      {bCats && <CategoryDialog onClose={() => setCats(false)} />}
    </main>
  )
}
