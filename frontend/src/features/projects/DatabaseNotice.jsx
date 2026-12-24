// Pengingat untuk Admin bila database online sudah lama tidak dicadangkan (backend/scripts/backup.py)
import { useEffect, useState } from 'react'
import { apiFetch } from '../../shared/api.service.js'
import { formatDateTime } from '../../shared/format.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Notice } from '../../shared/ui.jsx'

export default function DatabaseNotice() {
  const { t } = usePrefs()
  const [vState, setState] = useState(null) // { LastAt, Late }
  useEffect(() => {
    apiFetch('/projects/backup/status').then(setState, () => {})
  }, [])
  if (!vState?.Late) return null
  return <Notice sType="warn">{vState.LastAt ? t('dbLate', { date: formatDateTime(vState.LastAt) }) : t('dbNever')}</Notice>
}
