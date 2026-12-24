// Daftar project: siapa saja yang bisa membukanya. Admin tidak ditulis karena selalu bisa semua project.
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button } from '../../shared/ui.jsx'
import AccessChips from './AccessChips.jsx'
import { colorStyle } from '../projects/color.js'

export default function ProjectAccessTable({ aProjects, aMembers, onEdit }) {
  const { t } = usePrefs()
  return (
    <section className="card overflow-hidden">
      <table className="table users">
        <thead>
          <tr>
            <th>Project</th>
            <th>{t('members')}</th>
            <th>{t('access')}</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {aProjects.map((p) => {
            const aItems = aMembers.filter((v) => v.Access[p.ProjectId]).map((v) => ({ iId: v.UserId, sName: v.DisplayName, sShort: v.DisplayName, sAccess: v.Access[p.ProjectId] }))
            return (
              <tr key={p.ProjectId}>
                <td>
                  <span className="user-name">
                    <span className="project-code" style={colorStyle(p.Color)}>{p.Code}</span>
                    {p.Name}
                  </span>
                </td>
                <td className="max-md:hidden">{aItems.length}</td>
                <td className="user-access">
                  <AccessChips aItems={aItems} sNone={t('onlyAdmin')} />
                </td>
                <td>
                  <span className="user-actions">
                    <Button bSmall sKind="plain" disabled={!aMembers.length} onClick={() => onEdit(p)}>
                      {t('setAccess')}
                    </Button>
                  </span>
                </td>
              </tr>
            )
          })}
          {!aProjects.length && (
            <tr>
              <td colSpan={4} className="text-muted">
                {t('noMatch')}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </section>
  )
}
