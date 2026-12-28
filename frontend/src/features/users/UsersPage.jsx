// =========================
// USER & AKSES (Admin). Dua sudut pandang: per user (project apa saja) dan per project (siapa saja).
// =========================
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { apiFetch, apiPost, apiPut } from '../../shared/api.service.js'
import { useAuth } from '../../shared/AuthContext.jsx'
import Icon from '../../shared/Icon.jsx'
import Modal from '../../shared/Modal.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { useProjects } from '../../shared/ProjectsContext.jsx'
import { useSticky } from '../../shared/sticky.js'
import { useToast } from '../../shared/ToastContext.jsx'
import { Button, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import AccessDialog from './AccessDialog.jsx'
import NameDialog from './NameDialog.jsx'
import OneTimeLink from './OneTimeLink.jsx'
import ProjectAccessTable from './ProjectAccessTable.jsx'
import UsernameDialog from './UsernameDialog.jsx'
import UserTable from './UserTable.jsx'

export default function UsersPage() {
  const { t } = usePrefs()
  const { vUser: vMe, refresh } = useAuth()
  const { aProjects } = useProjects()
  const toast = useToast()
  const [aUsers, setUsers] = useState(null)
  const [bByProject, setByProject] = useSticky('byProject', false)
  const [vEdit, setEdit] = useState(null) // { vUser } atau { vProject } yang aksesnya sedang diatur
  const [sTeam, setTeam] = useState('')
  const [vName, setName] = useState(null) // { vUser } alias yang diubah, atau {} untuk label tim
  const [vRename, setRename] = useState(null) // user yang username-nya diganti
  const [vReset, setReset] = useState(null) // user yang dibuatkan link reset password
  const [vParams, setParams] = useSearchParams()
  const [bInvite, setInvite] = useState(false)
  const [vAsk, setAsk] = useState(null) // tindakan yang menunggu persetujuan: { sKind, vUser }
  const { sError, runLoad } = useAction()
  const { bBusy, sError: sAskError, setError, run } = useAction()
  const nPending = aUsers?.filter((v) => v.Status === 'PENDING').length ?? 0

  useEffect(() => {
    runLoad(async () => {
      const [aList, vTeam] = await Promise.all([apiFetch('/users'), apiFetch('/users/team')])
      setTeam(vTeam.Label)
      setUsers(aList)
    })
  }, [runLoad])

  // Dari lonceng: ?reset=ID membuka link reset, ?approve=ID membuka persetujuan. Yang sudah ditangani cukup terlihat di daftarnya.
  const iReset = Number(vParams.get('reset'))
  const iApprove = Number(vParams.get('approve'))
  useEffect(() => {
    if (!aUsers || (!iReset && !iApprove)) return
    const vFound = aUsers.find((v) => v.UserId === (iReset || iApprove))
    if (vFound && iReset && vFound.Status === 'ACTIVE') setReset(vFound)
    else if (vFound && iApprove && vFound.Status === 'PENDING') setEdit({ vUser: vFound })
    else toast(t('ntHandled'), 'warn')
    setParams({}, { replace: true })
  }, [aUsers, iReset, iApprove, setParams, toast, t])

  function ask(sKind, vUser) {
    setError('')
    setAsk({ sKind, vUser })
  }

  const confirm = () =>
    run(async () => {
      const sPath = `/users/${vAsk.vUser.UserId}`
      setUsers(vAsk.sKind === 'REJECT' ? await apiPost(`${sPath}/reject`) : await apiPut(`${sPath}/role`, { role: vAsk.sKind }))
      setAsk(null)
      toast(t(vAsk.sKind === 'REJECT' ? 'rejected' : 'roleSaved'))
    })

  async function saveName(text, fix) {
    if (vName.vUser) {
      setUsers(await apiPut(`/users/${vName.vUser.UserId}/alias`, { text, fix }))
      if (vName.vUser.UserId === vMe.UserId) refresh() // inisial di kanan atas ikut alias
    } else setTeam((await apiPut('/users/team', { text, fix })).Label)
    toast(t('savedWhat', { what: t(vName.vUser ? 'alias' : 'teamLabel') }))
  }

  async function saveUsername(vUser, username) {
    setUsers(await apiPut(`/users/${vUser.UserId}/username`, { username }))
    if (vUser.UserId === vMe.UserId) refresh()
    toast(t('savedWhat', { what: `Username ${username}` }))
  }

  async function saveUser(pChanges) {
    const bActive = vEdit.vUser.Status === 'ACTIVE'
    setUsers(await apiPut(`/users/${vEdit.vUser.UserId}/access`, { changes: pChanges }))
    toast(t(bActive ? 'accessSaved' : 'approved'))
  }

  // Disimpan satu per satu. Bila berhenti di tengah, yang sudah tersimpan langsung terlihat di daftar.
  async function saveProject(pChanges) {
    for (const [iUser, sAccess] of Object.entries(pChanges)) setUsers(await apiPut(`/users/${iUser}/access`, { changes: { [vEdit.vProject.ProjectId]: sAccess } }))
    toast(t('accessSaved'))
  }

  const vText = vAsk && {
    ADMIN: { sTitle: 'makeAdminTitle', sHint: 'makeAdminHint', sButton: 'makeAdmin' },
    MEMBER: { sTitle: 'makeMemberTitle', sHint: 'makeMemberHint', sButton: 'makeMember' },
    REJECT: { sTitle: 'rejectTitle', sHint: 'rejectHint', sButton: vAsk.vUser.Status === 'ACTIVE' ? 'revoke' : 'reject' },
  }[vAsk.sKind]
  const aMembers = useMemo(() => aUsers?.filter((v) => v.Role !== 'ADMIN' && v.Status === 'ACTIVE') ?? [], [aUsers])
  const editProject = useCallback((vProject) => setEdit({ vProject }), [])
  const vTeamButton = (
    <Button sKind="plain" className="md:ml-auto" onClick={() => setName({})}>
      <Icon sName="edit" />
      {t('teamLabel')}: {sTeam || '-'}
    </Button>
  )

  return (
    <main className="page">
      <div className="page-head">
        <div className="min-w-0 flex-1">
          <h1 className="page-title">{t('users')}</h1>
          <p className="text-muted">{t('usersHint')}</p>
        </div>
        <Button onClick={() => setInvite(true)}>
          <Icon sName="plus" />
          {t('invite')}
        </Button>
      </div>
      {nPending > 0 && <Notice sType="info">{t('pendingCount', { n: nPending })}</Notice>}
      {aProjects?.length === 0 && <Notice sType="info">{t('needProject')}</Notice>}
      <Notice>{sError}</Notice>
      {(!aUsers || !aProjects) && !sError && <p className="text-muted">{t('loading')}</p>}
      {aUsers && aProjects && (
        <>
          <div>
            <div className="segmented">
              {[false, true].map((b) => (
                <button key={String(b)} type="button" aria-pressed={bByProject === b} onClick={() => setByProject(b)}>
                  {t(b ? 'byProject' : 'byUser')}
                </button>
              ))}
            </div>
          </div>
          {bByProject ? (
            <ProjectAccessTable aProjects={aProjects} aMembers={aMembers} onEdit={editProject}>
              {vTeamButton}
            </ProjectAccessTable>
          ) : (
            <UserTable aUsers={aUsers} aProjects={aProjects} iMe={vMe?.UserId} sTeam={sTeam} onAlias={(vUser) => setName({ vUser })} onUsername={setRename} onReset={setReset} onEdit={(vUser) => setEdit({ vUser })} onAsk={ask}>
              {vTeamButton}
            </UserTable>
          )}
        </>
      )}
      {vReset && (
        <OneTimeLink
          sTitle={t('resetFor', { name: vReset.DisplayName })}
          sHint={t('resetHint')}
          sSend={t('resetSend')}
          sCreate={t('resetCreate')}
          onCreate={async () => `${location.origin}/reset/${(await apiPost(`/users/${vReset.UserId}/reset-link`)).Key}`}
          onClose={() => setReset(null)}
        />
      )}
      {bInvite && (
        <OneTimeLink
          sTitle={t('invite')}
          sHint={t('inviteHint')}
          sSend={t('inviteSend')}
          sCreate={t('inviteCreate')}
          onCreate={async () => `${location.origin}/register/${(await apiPost('/users/invite')).Key}`}
          onClose={() => setInvite(false)}
        />
      )}
      {vName && <NameDialog vUser={vName.vUser} vSample={aUsers.find((v) => v.UserId === vMe?.UserId) ?? aUsers[0]} sTeam={sTeam} onSave={saveName} onClose={() => setName(null)} />}
      {vRename && <UsernameDialog vUser={vRename} onSave={saveUsername} onClose={() => setRename(null)} />}
      {vEdit?.vUser && aProjects && (
        <AccessDialog
          sTitle={vEdit.vUser.DisplayName}
          sHint={vEdit.vUser.Status === 'ACTIVE' ? vEdit.vUser.Email : t('approveHint')}
          sSubmit={vEdit.vUser.Status === 'ACTIVE' ? undefined : t('approve')}
          sSearch={t('findProject')}
          aItems={aProjects.map((v) => ({ iId: v.ProjectId, sName: v.Name, sCode: v.Code, sColor: v.Color, sAccess: vEdit.vUser.Access[v.ProjectId] ?? 'NONE' }))}
          onSave={saveUser}
          onClose={() => setEdit(null)}
        />
      )}
      {vEdit?.vProject && (
        <AccessDialog
          sTitle={vEdit.vProject.Name}
          sHint={t('projectAccessHint')}
          sSearch={t('findUser')}
          aItems={aMembers.map((v) => ({ iId: v.UserId, sName: v.DisplayName, sSub: v.Email, sAccess: v.Access[vEdit.vProject.ProjectId] ?? 'NONE' }))}
          onSave={saveProject}
          onClose={() => setEdit(null)}
        />
      )}
      {vAsk && (
        <Modal
          sTitle={t(vText.sTitle, { name: vAsk.vUser.DisplayName })}
          onClose={() => setAsk(null)}
          vFoot={
            <>
              <Button sKind="plain" onClick={() => setAsk(null)}>
                {t('cancel')}
              </Button>
              <Button sKind={vAsk.sKind === 'REJECT' ? 'danger' : 'primary'} bBusy={bBusy} onClick={confirm}>
                {t(vText.sButton)}
              </Button>
            </>
          }
        >
          <p>{t(vText.sHint)}</p>
          <Notice>{sAskError}</Notice>
        </Modal>
      )}
    </main>
  )
}
