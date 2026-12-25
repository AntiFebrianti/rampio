// Link simulasi yang tampil langsung di bawah Expected Result, supaya penguji tidak perlu tahu ada kolom Simulation Link
import Icon from '../../shared/Icon.jsx'
import { usePrefs } from '../../shared/PrefsContext.jsx'

export default function SimLink({ sUrl }) {
  const { t } = usePrefs()
  if (!/^https?:\/\/\S+$/i.test(sUrl?.trim() ?? '')) return null
  // Ketukan pada link tidak ikut membuka form atau mengedit sel
  const stop = (e) => e.stopPropagation()
  return (
    <a className="sim-link" href={sUrl.trim()} target="_blank" rel="noopener noreferrer" title={sUrl} onClick={stop} onDoubleClick={stop} onKeyDown={stop}>
      <Icon sName="link" />
      {t('simOpen')}
    </a>
  )
}
