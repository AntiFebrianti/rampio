// Daftar user: status, peran, ringkasan akses, dan tombol untuk mengaturnya
import { useMemo } from 'react'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import DataTable from '../../shared/table/DataTable.jsx'
import useTable from '../../shared/table/useTable.js'
import { Button } from '../../shared/ui.jsx'
import { initials, picName, vACCESS_TEXT } from './access.js'
import AccessChips from './AccessChips.jsx'

const vSTATUS = { ACTIVE: ['chip-green', 'Active'], PENDING: ['chip-yellow', 'Pending'], REJECTED: ['chip-gray', 'Rejected'] }
const roleOf = (v) => (v.Role === 'ADMIN' ? 'Admin' : 'Member')

export default function UserTable({ aUsers, aProjects, iMe, sTeam, onEdit, onAsk, onAlias, onUsername, onReset, children }) {
  const { t } = usePrefs()
  // Yang dicari, disaring, dan diurutkan. Tampilan selnya ada di vCells.
  const aData = useMemo(() => {
    const list = (v) => {
      if (v.Role === 'ADMIN') return [t('allProjects')]
      const a = aProjects.filter((p) => v.Access[p.ProjectId]).map((p) => `${p.Code} · ${vACCESS_TEXT[v.Access[p.ProjectId]]}`)
      return a.length ? a : [t('accessNone')]
    }
    return [
      { sKey: 'User', sLabel: 'User', get: (v) => v.DisplayName, sClass: 'min-w-64' },
      { sKey: 'More', bHidden: true, get: (v) => `${v.Email} ${v.Username} ${picName(v, sTeam)}` },
      { sKey: 'Status', sLabel: 'Status', get: (v) => vSTATUS[v.Status][1], aOrder: ['Pending', 'Active', 'Rejected'] },
      { sKey: 'Role', sLabel: 'Role', get: roleOf },
      { sKey: 'Access', sLabel: t('access'), get: (v) => list(v).join(', '), list, sClass: 'is-wide' },
    ]
  }, [aProjects, sTeam, t])
  const vTable = useTable(aUsers, aData, 'user')

  const vCells = {
    User: (v) => (
      <span className="user-name">
        <span className="avatar">{initials(v)}</span>
        <span className="min-w-0">
          {v.DisplayName} {v.UserId === iMe && <span className="font-normal text-muted">({t('you')})</span>}
          <span className="block font-normal break-all text-muted">{v.Email}</span>
          <span className="block text-[13px] font-normal text-muted">PIC: {picName(v, sTeam)}</span>
        </span>
      </span>
    ),
    Status: (v) => <span className={`chip ${vSTATUS[v.Status][0]}`}>{vSTATUS[v.Status][1]}</span>,
    Role: (v) => (
      <select className="field-input role-select" aria-label={`Role ${v.DisplayName}`} title={v.UserId === iMe ? t('roleSelf') : undefined} value={v.Role} disabled={v.UserId === iMe || v.Status !== 'ACTIVE'} onChange={(e) => onAsk(e.target.value, v)}>
        <option value="ADMIN">Admin</option>
        <option value="MEMBER">Member</option>
      </select>
    ),
    Access: (v) =>
      v.Role === 'ADMIN' ? (
        <span className="text-muted">{t('allProjects')}</span>
      ) : (
        <AccessChips sKey={`u${v.UserId}`} aItems={aProjects.filter((p) => v.Access[p.ProjectId]).map((p) => ({ iId: p.ProjectId, sName: p.Name, sShort: p.Code, sAccess: v.Access[p.ProjectId] }))} sNone={t('accessNone')} />
      ),
  }

  function actions(v) {
    const bActive = v.Status === 'ACTIVE'
    return (
      <span className="user-actions">
        <Button bSmall sKind="plain" onClick={() => onAlias(v)}>
          {t('setAlias')}
        </Button>
        <Button bSmall sKind="plain" onClick={() => onUsername(v)}>
          {t('unChange')}
        </Button>
        {bActive && v.UserId !== iMe && (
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
    )
  }

  const aColumns = [...aData.map((c) => ({ ...c, render: vCells[c.sKey] })), { sKey: 'Actions', sLabel: '', bPlain: true, render: actions, sClass: 'max-w-none!' }]
  return (
    <DataTable vTable={vTable} aColumns={aColumns} rowKey={(v) => v.UserId} rowClass={(v) => (v.Status === 'PENDING' ? 'user-pending' : '')} sSearch={t('findUser')}>
      {children}
    </DataTable>
  )
}
