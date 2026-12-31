// Pengingat untuk Admin bila database online sudah lama tidak dicadangkan (otomatis: backend/services/backup, atau lewat scripts/backup.py)
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiFetch } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Notice } from '../../shared/ui.jsx'

export default function DatabaseNotice() {
  const { t } = usePrefs()
  const [vState, setState] = useState(null) // { On, LastAt, Late }
  useEffect(() => {
    apiFetch('/projects/backup/status').then(setState, () => {})
  }, [])
  if (!vState?.Late) return null
  if (vState.On)
    return (
      <Notice sType="warn">
        {t('bkLate')}{' '}
        <Link to="/backups" className="link">
          {t('bkLateOpen')}
        </Link>
      </Notice>
    )
  return <Notice sType="warn">{vState.LastAt ? t('dbLate', { date: formatDateTime(vState.LastAt) }) : t('dbNever')}</Notice>
}
