// Backup belum disambungkan (BACKUP_STORE_URL kosong): Admin mendapat perintahnya, yang lain diminta menghubungi Admin
import { useAuth } from '../../shared/AuthContext.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'
import { Notice } from '../../shared/ui.jsx'

export default function NotConnected() {
  const { t } = usePrefs()
  const { bAdmin } = useAuth()
  return (
    <Notice sType="info">
      {t('bkOff')} {t(bAdmin ? 'bkOffAdmin' : 'bkOffMember')}
    </Notice>
  )
}
