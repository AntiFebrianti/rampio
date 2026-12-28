// =========================
// MASTER PER PROJECT: lima bagian yang bisa dilipat (lists.js). Nilai baru dari form otomatis masuk ke sini.
// =========================
import { useEffect, useMemo, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useSticky } from '../../shared/sticky.js'
import { Button, IconButton } from '../../shared/ui.jsx'
import { aSECTIONS } from './lists.js'
import MasterDialog from './MasterDialog.jsx'
import { aLEVEL_NAMES, buildTree, filterTree, vCHILD_LEVELS } from './tree.js'
import ValueLists from './ValueLists.jsx'

const aCOLORS = ['blue', 'purple', 'green', 'gray']

export default function MasterPage() {
  const { t } = usePrefs()
  const { vProject, vMaster, setMaster, loadMaster } = useOutletContext()
  const [sFind, setFind] = useSticky('find', '')
  const [vItem, setItem] = useState(null)
  const [aShut, setShut] = useSticky('shut', []) // bagian yang dilipat
  const [aFold, setFold] = useSticky('fold', []) // cabang yang dilipat di dalam pohonnya
  const bEdit = vProject.Access !== 'VIEW'
  const bManage = vProject.Access === 'MANAGE'
  const aTree = useMemo(() => filterTree(vMaster ? buildTree(vMaster) : [], sFind.trim().toLowerCase()), [vMaster, sFind])
  // Jumlah pemakaian selalu dihitung ulang saat halaman dibuka
  useEffect(() => {
    loadMaster().catch(() => {})
  }, [loadMaster])

  const sPath = `/projects/${vProject.ProjectId}/master`

  const setSection = (sKey, bOpen) => setShut((a) => (bOpen ? a.filter((s) => s !== sKey) : [...a.filter((s) => s !== sKey), sKey]))
  const foldNode = (iNode, bOpen) => setFold((a) => (a.includes(iNode) !== bOpen ? a : bOpen ? a.filter((n) => n !== iNode) : [...a, iNode]))
  const addNode = (nLevel, pParent) =>
    setItem({ sLabel: aLEVEL_NAMES[nLevel], sPath: `${sPath}/nodes`, vBody: { level: nLevel, parentId: pParent?.NodeId ?? 0 }, sUnder: pParent?.Name })
  const editNode = (v) => setItem({ sLabel: aLEVEL_NAMES[v.Level], sPath: `${sPath}/nodes/${v.NodeId}`, sName: v.Name, nUsed: v.nUsed })

  function line(v) {
    return (
      <span className={`node-line level-${v.Level}`}>
        <span className={`chip chip-${aCOLORS[v.Level]}`}>{aLEVEL_NAMES[v.Level]}</span>
        <b className="min-w-0 break-words">{v.Name}</b>
        {v.nUsed > 0 && <span className="text-muted">{t('usedBy', { n: v.nUsed })}</span>}
        <span className="node-actions" onClick={(e) => e.preventDefault()}>
          {bEdit &&
            vCHILD_LEVELS[v.Level].map((n) => (
              <Button key={n} bSmall sKind="add" onClick={() => addNode(n, v)}>
                <Icon sName="plus" />
                {aLEVEL_NAMES[n]}
              </Button>
            ))}
          {bManage && <IconButton sIcon="edit" sLabel={`${t('edit')} ${v.Name}`} onClick={() => editNode(v)} />}
        </span>
      </span>
    )
  }

  function node(v) {
    if (!v.aChildren.length) return <div key={v.NodeId} className={`node level-${v.Level}`}>{line(v)}</div>
    return (
      <details key={v.NodeId} className={`node level-${v.Level}`} open={!aFold.includes(v.NodeId)} onToggle={(e) => e.target === e.currentTarget && foldNode(v.NodeId, e.currentTarget.open)}>
        <summary>
          <Icon sName="down" />
          {line(v)}
        </summary>
        <div className="node-children">{v.aChildren.map(node)}</div>
      </details>
    )
  }

  return (
    <main className="page">
      <div className="page-head">
        <div>
          <h1 className="page-title">Master</h1>
          <p className="text-muted">{t('masterHint')}</p>
        </div>
        <span className="ml-auto flex flex-wrap gap-2.5">
          <Button sKind="plain" onClick={() => setShut(aShut.length ? [] : aSECTIONS.map((v) => v.sKey))}>
            {t(aShut.length ? 'openAll' : 'closeAll')}
          </Button>
        </span>
        <input type="search" className="field-input md:w-64" placeholder={t('masterFind')} aria-label={t('masterFind')} value={sFind} onChange={(e) => setFind(e.target.value)} />
      </div>
      {!vMaster && <p className="text-muted">{t('loading')}</p>}
      {vMaster &&
        aSECTIONS.map((v, i) => (
          <details key={v.sKey} className="card master-section" open={!aShut.includes(v.sKey)} onToggle={(e) => setSection(v.sKey, e.currentTarget.open)}>
            <summary>
              <Icon sName="down" />
              <span className="min-w-0 flex-1">
                <span className="block text-lg font-bold">
                  {i + 1}. {t(v.sKey)}
                </span>
                <span className="text-muted">{t(`${v.sKey}Hint`)}</span>
              </span>
              {i === 0 && bEdit && (
                <span onClick={(e) => e.preventDefault()}>
                  <Button onClick={() => addNode(0)}>
                    <Icon sName="plus" />
                    Application
                  </Button>
                </span>
              )}
            </summary>
            {i === 0 && (aTree.length ? <div className="tree">{aTree.map(node)}</div> : <p className="px-5 pb-5 text-muted">{t(sFind ? 'noMatch' : 'masterEmpty')}</p>)}
            {v.aLists && <ValueLists aLists={v.aLists} vMaster={vMaster} sFind={sFind.trim().toLowerCase()} sPath={`${sPath}/values`} bEdit={bEdit} bManage={bManage} onItem={setItem} />}
            {v.aFixed && (
              <dl className="master-fixed">
                {v.aFixed.map(([sLabel, vColors]) => (
                  <div key={sLabel}>
                    <dt>{sLabel}</dt>
                    <dd>
                      {Object.entries(vColors).map(([sValue, sColor]) => (
                        <span key={sValue} className={`chip chip-${sColor}`}>
                          {sValue}
                        </span>
                      ))}
                    </dd>
                  </div>
                ))}
              </dl>
            )}
          </details>
        ))}
      {vItem && <MasterDialog vItem={vItem} onSaved={setMaster} onClose={() => setItem(null)} />}
    </main>
  )
}
