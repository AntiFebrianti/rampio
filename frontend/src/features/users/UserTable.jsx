// Daftar user: status, peran, ringkasan akses, dan tombol untuk mengaturnya
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Button } from '../../shared/ui.jsx'
import { initials, picName } from './access.js'
import AccessChips from './AccessChips.jsx'

const vSTATUS = { ACTIVE: ['chip-green', 'Active'], PENDING: ['chip-yellow', 'Pending'], REJECTED: ['chip-gray', 'Rejected'] }

export default function UserTable({ aUsers, aProjects, iMe, sTeam, onEdit, onAsk, onAlias, onReset }) {
  const { t } = usePrefs()
  return (
    <section className="card overflow-hidden">
      <table className="table users">
        <thead>
          <tr>
            <th>User</th>
            <th>Status</th>
            <th>Role</th>
            <th>{t('access')}</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {aUsers.map((v) => {
            const bActive = v.Status === 'ACTIVE'
            const bMe = v.UserId === iMe
            const aItems = aProjects.filter((p) => v.Access[p.ProjectId]).map((p) => ({ iId: p.ProjectId, sName: p.Name, sShort: p.Code, sAccess: v.Access[p.ProjectId] }))
            return (
              <tr key={v.UserId} className={v.Status === 'PENDING' ? 'user-pending' : ''}>
                <td>
                  <span className="user-name">
                    <span className="avatar">{initials(v.DisplayName)}</span>
                    <span className="min-w-0">
                      {v.DisplayName} {bMe && <span className="font-normal text-muted">({t('you')})</span>}
                      <span className="block font-normal break-all text-muted">{v.Email}</span>
                      <span className="block text-[13px] font-normal text-muted">PIC: {picName(v, sTeam)}</span>
                    </span>
                  </span>
                </td>
                <td>
                  <span className={`chip ${vSTATUS[v.Status][0]}`}>{vSTATUS[v.Status][1]}</span>
                </td>
                <td>
                  <select className="field-input role-select" aria-label={`Role ${v.DisplayName}`} title={bMe ? t('roleSelf') : undefined} value={v.Role} disabled={bMe || !bActive} onChange={(e) => onAsk(e.target.value, v)}>
                    <option value="ADMIN">Admin</option>
                    <option value="MEMBER">Member</option>
                  </select>
                </td>
                <td className="user-access">{v.Role === 'ADMIN' ? <span className="text-muted">{t('allProjects')}</span> : <AccessChips aItems={aItems} sNone={t('accessNone')} />}</td>
                <td>
                  <span className="user-actions">
                    <Button bSmall sKind="plain" onClick={() => onAlias(v)}>
                      {t('setAlias')}
                    </Button>
                    {bActive && !bMe && (
                      <Button bSmall sKind="plain" onClick={() => onReset(v)}>
                        {t('resetButton')}
                      </Button>
                    )}
                    {v.Role !== 'ADMIN' && (
                      <Button bSmall sKind={bActive ? 'plain' : 'primary'} disabled={!aProjects.length} onClick={() => onEdit(v)}>
                        {t(bActive ? 'setAccess' : 'approve')}
                      </Button>
                    )}
                    {v.Role !== 'ADMIN' && v.Status !== 'REJECTED' && (
                      <Button bSmall sKind="danger" onClick={() => onAsk('REJECT', v)}>
                        {t(bActive ? 'revoke' : 'reject')}
                      </Button>
                    )}
                  </span>
                </td>
              </tr>
            )
          })}
          {!aUsers.length && (
            <tr>
              <td colSpan={5} className="text-muted">
                {t('noMatch')}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </section>
  )
}
