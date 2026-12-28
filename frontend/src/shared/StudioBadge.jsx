// =========================
// LABEL PENGELOLA: "Managed by / Powered by AntiasTech". Tidak pernah ada di PPT, PDF, atau mode presentasi.
// bFull = logo lengkap untuk halaman masuk. bMark = lambangnya saja, untuk sidebar yang diciutkan.
// =========================
import sLogo from '../assets/brand/antiastech-logo.svg?raw'
import sMark from '../assets/brand/antiastech-mark.svg'
import { bPOWERED, sSTUDIO } from './brand.js'
import { usePrefs } from './PrefsContext.jsx'
import SvgImage from './SvgImage.jsx'

export default function StudioBadge({ bFull, bMark, className = '' }) {
  const { t } = usePrefs()
  const sBy = t(bPOWERED ? 'poweredBy' : 'managedBy')
  if (bFull)
    return (
      <p className={`studio-full ${className}`}>
        <span>{sBy}</span>
        <SvgImage sSvg={sLogo} />
        <span className="sr-only">{sSTUDIO}</span>
      </p>
    )
  return (
    <p className={`studio ${className}`} title={bMark ? `${sBy} ${sSTUDIO}` : undefined}>
      <img src={sMark} alt={bMark ? `${sBy} ${sSTUDIO}` : ''} />
      {!bMark && `${sBy} ${sSTUDIO}`}
    </p>
  )
}
