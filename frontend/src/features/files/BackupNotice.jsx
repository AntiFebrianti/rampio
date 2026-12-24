// Pengingat di Overview bila ada gambar yang belum dicadangkan. Tombolnya ada di Properties > Picture backup.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiFetch } from '../../shared/api.service.js'
import { usePrefs } from '../../shared/PrefsContext.jsx'

export default function BackupNotice({ vProject }) {
  const { t } = usePrefs()
  const [nNew, setNew] = useState(0)
  useEffect(() => {
    apiFetch(`/projects/${vProject.ProjectId}/files-backup`).then((v) => setNew(v.Files.filter((x) => x.FileId > v.LastId).length), () => {})
  }, [vProject.ProjectId])
  if (!nNew) return null
  return (
    <p className="notice notice-info">
      {t('zipNew', { n: nNew })}{' '}
      <Link to={`/p/${vProject.Code}/properties/backup`} className="link">
        {t('zipOpen')}
      </Link>
    </p>
  )
}
