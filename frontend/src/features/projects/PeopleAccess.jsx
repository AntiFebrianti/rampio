// =========================
// SIAPA SAJA YANG MENDAPAT AKSES di pengajuan project. Dipakai pengaju (mengusulkan) dan Admin (mengubah sebelum menyetujui).
// aRows = [{ UserId, Name, Access }]. iFixed = pengaju di formulirnya sendiri, selalu Manage. vAsked = usulan awal, supaya Admin melihat apa yang ia ubah.
// =========================
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { IconButton, Notice } from '../../shared/ui.jsx'
import useAction from '../../shared/useAction.js'
import { aACCESS, vACCESS_TEXT } from '../users/access.js'

export default function PeopleAccess({ aRows, iFixed, vAsked, onChange }) {
  const { t } = usePrefs()
  const { sError, runLoad } = useAction()
  const [aPeople, setPeople] = useState([])
  useEffect(() => {
    runLoad(async () => setPeople(await apiFetch('/projects/requests/people')))
  }, [runLoad])
  const aFree = aPeople.filter((v) => v.UserId !== iFixed && !aRows.some((x) => x.UserId === v.UserId))
  const set = (iUser, Access) => onChange(aRows.map((v) => (v.UserId === iUser ? { ...v, Access } : v)))

  return (
    <fieldset className="field">
      <legend className="plan-label">{t('rqPeople')}</legend>
      <ul className="people-rows">
        {aRows.map((v) => {
          const sWas = vAsked && (vAsked[v.UserId] ?? 'NONE')
          return (
            <li key={v.UserId} className={vAsked && sWas !== v.Access ? 'is-changed' : ''}>
              <span className="min-w-0 flex-1 break-words">
                {v.Name}
                {vAsked && sWas !== v.Access && <span className="block text-[13px] text-muted">{t('rqAsked', { access: vACCESS_TEXT[sWas] })}</span>}
              </span>
              <select className="field-input w-auto" aria-label={t('rqAccess', { name: v.Name })} disabled={v.UserId === iFixed} value={v.Access} onChange={(e) => set(v.UserId, e.target.value)}>
                {aACCESS.filter(([s]) => vAsked || s !== 'NONE').map(([s, sText]) => (
                  <option key={s} value={s}>
                    {sText}
                  </option>
                ))}
              </select>
              {!vAsked && <IconButton sIcon="close" sLabel={t('rqRemove', { name: v.Name })} disabled={v.UserId === iFixed} onClick={() => onChange(aRows.filter((x) => x !== v))} />}
            </li>
          )
        })}
      </ul>
      {aFree.length > 0 && (
        <select className="field-input" aria-label={t('rqAddPerson')} value="" onChange={(e) => onChange([...aRows, { ...aFree.find((v) => v.UserId === Number(e.target.value)), Access: 'VIEW' }])}>
          <option value="">{t('rqAddPerson')}</option>
          {aFree.map((v) => (
            <option key={v.UserId} value={v.UserId}>
              {v.Name}
            </option>
          ))}
        </select>
      )}
      <p className="field-hint">{t(vAsked ? 'rqPeopleAdmin' : 'rqPeopleHint')}</p>
      <Notice>{sError}</Notice>
    </fieldset>
  )
}

export const accessMap = (aRows) => Object.fromEntries(aRows.map((v) => [v.UserId, v.Access]))
