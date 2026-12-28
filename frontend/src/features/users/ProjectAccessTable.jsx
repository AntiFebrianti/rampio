// Daftar project: siapa saja yang bisa membukanya. Admin tidak ditulis karena selalu bisa semua project.
import { useMemo } from 'react'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import DataTable from '../../shared/table/DataTable.jsx'
import useTable from '../../shared/table/useTable.js'
import { Button } from '../../shared/ui.jsx'
import { colorStyle } from '../projects/color.js'
import { vACCESS_TEXT } from './access.js'
import AccessChips from './AccessChips.jsx'

export default function ProjectAccessTable({ aProjects, aMembers, onEdit, children }) {
  const { t } = usePrefs()
  const aColumns = useMemo(() => {
    const members = (p) => aMembers.filter((v) => v.Access[p.ProjectId])
    const list = (p) => {
      const a = members(p).map((v) => `${v.DisplayName} · ${vACCESS_TEXT[v.Access[p.ProjectId]]}`)
      return a.length ? a : [t('onlyAdmin')]
    }
    return [
      {
        sKey: 'Project', sLabel: 'Project', get: (p) => p.Name, sClass: 'min-w-56',
        render: (p) => (
          <span className="user-name">
            <span className="project-code" style={colorStyle(p.Color)}>
              {p.Code}
            </span>
            {p.Name}
          </span>
        ),
      },
      { sKey: 'Code', bHidden: true, get: (p) => p.Code },
      { sKey: 'Members', sLabel: t('members'), get: (p) => String(members(p).length), sClass: 'max-md:hidden' },
      {
        sKey: 'Access', sLabel: t('access'), get: (p) => list(p).join(', '), list, sClass: 'is-wide',
        render: (p) => <AccessChips sKey={`p${p.ProjectId}`} aItems={members(p).map((v) => ({ iId: v.UserId, sName: v.DisplayName, sShort: v.DisplayName, sAccess: v.Access[p.ProjectId] }))} sNone={t('onlyAdmin')} />,
      },
      {
        sKey: 'Actions', sLabel: '', bPlain: true, get: () => '',
        render: (p) => (
          <span className="user-actions">
            <Button bSmall sKind="plain" disabled={!aMembers.length} onClick={() => onEdit(p)}>
              {t('setAccess')}
            </Button>
          </span>
        ),
      },
    ]
  }, [aMembers, onEdit, t])
  const vTable = useTable(aProjects, aColumns, 'project')
  return (
    <DataTable vTable={vTable} aColumns={aColumns} rowKey={(p) => p.ProjectId} sSearch={t('findProject')}>
      {children}
    </DataTable>
  )
}
